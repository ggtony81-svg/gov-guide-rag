"""导办：把一句话描述收敛成 top-3 候选事项。

导办和问答共用同一套检索与判定：先检索，再过判定层；判定通过才给候选，
判定不通过就转人工。分数只用来提示“把握较高/一般”，不再决定是否跳过判定。
泛问（如“残疾人有啥补贴”）没有单个对应事项，改为列 top3 候选，不按事项判死。
这样同一句话从导办或问答进来，结论一致，不会出现“导办推候选、问答拒答”。
"""
import re

from app.rag import judge as judge_svc
from app.rag import retriever as R
from app.services.query_type import is_category_query

KIND_ORDER = ("概览", "受理条件", "申请材料", "办理流程", "设定依据")

# 概览块是「字段：值。字段：值。」的固定写法，抽几个卡片上要显示的字段
FIELD_PAT = {
    "address": r"办理地点：(.+?)(?:。|$)",
    "hours": r"办理时间：(.+?)(?:。|$)",
    "limit": r"承诺办结时限：(.+?)(?:。|；|$)",
    "legal_limit": r"法定办结时限：(.+?)(?:。|；|$)",
    "channel": r"办理形式：(.+?)(?:。|；|$)",
    "phone": r"(?:咨询电话|联系电话)：(.+?)(?:。|；|$)",
}

HARD_LOW = 0.30      # 低于此分直接判「没有这件事」，省一次模型调用
SURE = 0.85          # 高于此分只影响提示语，不再跳过判定层


def _fmt(text):
    text = (text or "").strip()
    return text[:120] + "…" if len(text) > 120 else text


def _overview(r, item_name):
    for d in r.docs:
        if d["item"] == item_name and d["kind"] == "概览":
            return d["text"]
    return ""


def _fields(overview):
    out = {}
    for key, pat in FIELD_PAT.items():
        m = re.search(pat, overview)
        if m:
            out[key] = _fmt(m.group(1).strip("；， "))
    return out


def _material_names(r, item_name, limit=4):
    for d in r.docs:
        if d["item"] == item_name and d["kind"] == "申请材料":
            from app.services.materials import parse
            return [m["name"] for m in parse(d["text"])[:limit]]
    return []


def _cards(r, cands, n):
    out = []
    for name in R.uniq_items(cands, n):
        best = next(c for c in cands if c.item == name)
        out.append({
            "item": name,
            "dept": best.dept,
            "rerank": round(best.rerank, 4),
            "fields": _fields(_overview(r, name)),
            "materials": _material_names(r, name),
            "url": best.url,
            "matched_kind": best.kind,
        })
    return out


def _judge_candidates(cands, n=3):
    out, seen = [], set()
    for c in cands:
        if c.item in seen:
            continue
        seen.add(c.item)
        out.append({"item": c.item, "text": c.text})
        if len(out) >= n:
            break
    return out


def guide(query, top_n=3, use_judge=True):
    r = R.get_retriever()
    cands, trace = r.search(query, top_k=10)
    top1 = cands[0].rerank if cands else 0.0

    items, level, hint = [], "high", ""
    if top1 < HARD_LOW:
        level = "low"
        hint = ("没有找到足够接近的事项（最高匹配分 %.2f）。可能这件事不在市级指南库里——"
                "个体户登记、户口迁移、身份证这类在区县或街道办理，市级库不收录。"
                "建议换一种说法再试，或转人工留言。" % top1)
    else:
        if is_category_query(query):
            # 泛问没有单个对应事项，列 top3 候选，不按单个事项判死。
            level = "medium"
            hint = "这个问题可能涉及多个事项，请确认具体事项后查看完整指南。"
            items = _cards(r, cands, top_n)
        else:
            # 分数只决定提示语；可不可答由判定层统一决定，导办和问答共用这一个结论。
            level = "high" if top1 >= SURE else "medium"
            if use_judge:
                try:
                    j = judge_svc.judge(query, _judge_candidates(cands), use_cache=True)
                except Exception as e:
                    print("[warn] guide judge 失败，转人工：%s" % e)
                    level = "low"
                    hint = "判定服务暂时不可用，已转人工。请稍后重试。"
                else:
                    if not j["can_answer"]:
                        level = "low"
                        hint = ("候选事项与你要办的事对不上（%s），系统不硬推。"
                                "建议换一种说法，或转人工留言。" % (j.get("reason") or "判定为不相关"))
            if level != "low":
                items = _cards(r, cands, top_n)
                if level == "medium":
                    hint = "匹配把握一般（最高分 %.2f），请确认是不是下面这件事。" % top1

    return {"query": query, "items": items, "expanded": trace["expanded"],
            "merged": trace["merged"], "confidence": level, "hint": hint,
            "trace": trace}