"""问答编排：检索 → 判定 → 组证据 → 生成 → 落日志。

一次问答的完整链路都在这里，接口层只负责收参数和返回 JSON。
"""
import json
import time

from app.core import db
from app.rag import generate, judge
from app.rag import retriever as R
from app.services.query_type import is_category_query

SERVICE_DOWN = ("系统暂时无法完成判定或生成，问题已转人工。"
                "请稍后重试，或拨打 12345 政务服务便民热线。")


def latest_notice(item_name):
    """关联公告：只取已发布、且挂在这个事项上的最新一条。"""
    if not item_name:
        return None
    try:
        return db.query(
            "SELECT title, body, item_name, publisher, publish_time FROM notice "
            "WHERE status='已发布' AND item_name=%s "
            "ORDER BY publish_time DESC, id DESC LIMIT 1", (item_name,), one=True)
    except Exception:
        return None


def judge_candidates(cands, n=3):
    """判定层只看每个候选事项最靠前的那一块，不给全量事项表。"""
    out, seen = [], set()
    for c in cands:
        if c.item in seen:
            continue
        seen.add(c.item)
        out.append({"item": c.item, "text": c.text})
        if len(out) >= n:
            break
    return out


def _top_items(cands, n=3):
    """按事项去重：一个事项五块，不能把同一件事占满三个位置。"""
    out, seen = [], set()
    for c in cands:
        if c.item in seen:
            continue
        seen.add(c.item)
        out.append({"item": c.item, "dept": c.dept, "kind": c.kind,
                    "rerank": round(c.rerank, 4)})
        if len(out) >= n:
            break
    return out


def _category_answer(cands, n=3):
    """泛问没有单个对应事项：把 top3 事项列出来，不生成单一答案。"""
    chosen, seen = [], set()
    for c in cands:
        if c.item in seen:
            continue
        seen.add(c.item)
        chosen.append(c)
        if len(chosen) >= n:
            break
    evidence = [{"item": c.item, "kind": c.kind, "text": c.text,
                 "url": c.url, "dept": c.dept} for c in chosen]
    lines = ["这个问题可能涉及以下事项，请选择具体事项查看办理指南："]
    for i, c in enumerate(chosen, 1):
        lines.append("%d. %s（%s）" % (i, c.item, c.dept or "办理部门见指南"))
    lines.append("每个事项的办理地点、时限和材料可在事项详情或问答中继续查看。")
    citations = [{"n": i, "item": e["item"], "kind": e["kind"], "url": e["url"]}
                 for i, e in enumerate(evidence, 1)]
    return "\n".join(lines), evidence, citations


def _log(query, top_item, answer, citations, ev_count, refused, reason,
         judge_reason, latency_ms):
    try:
        db.execute(
            "INSERT INTO qa_log (query, top_item, answer, citations, evidence_count, "
            "refused, refuse_reason, judge_reason, latency_ms) "
            "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)",
            (query, top_item or "", answer, json.dumps(citations),
             ev_count, 1 if refused else 0, reason, judge_reason, latency_ms))
    except Exception as e:                     # 日志失败不能拖垮问答
        print("[warn] qa_log 写入失败：%s" % e)


def _to_agent(query, top_item, reason):
    """答不上来就进导办员待办；同一问题一小时内不重复插。"""
    try:
        dup = db.query(
            "SELECT id FROM question WHERE query=%s AND status='待答复' "
            "AND created_at > DATE_SUB(NOW(), INTERVAL 1 HOUR) LIMIT 1", (query,), one=True)
        if not dup:
            db.execute(
                "INSERT INTO question (query, guess_item, reason) VALUES (%s,%s,%s)",
                (query, top_item or "", reason[:300]))
    except Exception as e:
        print("[warn] question 写入失败：%s" % e)


def _judge_safe(query, cands, use_cache=True):
    """判定服务失败时返回不可答，让问答走转人工，不把 500 抛给前端。"""
    try:
        return judge.judge(query, cands, use_cache=use_cache)
    except Exception as e:
        print("[warn] judge 失败，转人工：%s" % e)
        return {"can_answer": False, "reason": "判定服务暂时不可用，已转人工",
                "cached": False, "_error": True}


def _generate_safe(query, evidence, use_cache=True):
    """生成服务失败时返回空答案，由调用方转人工。"""
    try:
        return generate.generate(query, evidence, use_cache=use_cache)
    except Exception as e:
        print("[warn] generate 失败，转人工：%s" % e)
        return {"grounded": False, "answer": "", "_error": True}


def ask(query, use_cache=True):
    """返回结构化结果，接口层直接序列化。"""
    t0 = time.time()
    r = R.get_retriever()
    cands, trace = r.search(query)
    top_items = R.uniq_items(cands, 3)

    # 泛问没有单个对应事项：列 top3 候选，不调用判定/生成，避免按事项粒度误拒。
    if is_category_query(query) and cands and cands[0].rerank >= 0.30:
        answer, evidence, citations = _category_answer(cands)
        notice = latest_notice(top_items[0]) if top_items else None
        latency = int((time.time() - t0) * 1000)
        _log(query, top_items[0] if top_items else "", answer,
             [c["n"] for c in citations], len(evidence), False,
             "泛问，列出候选事项", "泛问，列出候选事项", latency)
        return {
            "query": query,
            "refused": False,
            "refuse_reason": "",
            "answer": answer,
            "citations": citations,
            "evidence": [dict(e, n=i) for i, e in enumerate(evidence, 1)],
            "top_items": _top_items(cands),
            "judge": {"can_answer": True, "reason": "泛问，列出候选事项", "cached": False},
            "notice": notice,
            "latency_ms": latency,
            "trace": trace,
        }

    judged = _judge_safe(query, judge_candidates(cands), use_cache=use_cache)
    notice = latest_notice(top_items[0]) if top_items else None

    evidence, answer, citations, refused, reason = [], "", [], False, ""
    if not judged["can_answer"]:
        refused, reason = True, judged.get("reason") or "候选事项与问题对不上"
        answer = SERVICE_DOWN if judged.get("_error") else generate.REFUSAL_TEXT
    else:
        evidence = R.build_evidence(r, cands, notice=notice, n=4)
        g = _generate_safe(query, evidence, use_cache=use_cache)
        if g.get("_error"):
            refused, reason = True, "生成服务暂时不可用，已转人工"
            answer = SERVICE_DOWN
        elif not g.get("grounded") or not (g.get("answer") or "").strip():
            refused, reason = True, "生成层判定证据不足"
            answer = generate.REFUSAL_TEXT
        else:
            answer, citations = g["answer"], g.get("citations", [])

    latency = int((time.time() - t0) * 1000)
    top_item = top_items[0] if top_items else ""
    _log(query, top_item, answer, citations, len(evidence), refused, reason,
         judged.get("reason", ""), latency)
    if refused:
        _to_agent(query, top_item, reason)

    cited = [{"n": c, "item": evidence[c - 1]["item"], "kind": evidence[c - 1]["kind"],
              "url": evidence[c - 1].get("url", "")} for c in citations if 0 < c <= len(evidence)]

    return {
        "query": query,
        "refused": refused,
        "refuse_reason": reason,
        "answer": answer,
        "citations": cited,
        "evidence": [dict(e, n=i) for i, e in enumerate(evidence, 1)],
        "top_items": _top_items(cands),
        "judge": {"can_answer": judged["can_answer"], "reason": judged.get("reason", ""),
                  "cached": judged.get("cached", False)},
        "notice": notice,
        "latency_ms": latency,
        "trace": trace,
    }