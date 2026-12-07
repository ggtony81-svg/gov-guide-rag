"""带引用的答案生成：只用任务书里的「大语言模型 API」，走 OpenAI 兼容的 /chat/completions。

约束写死在提示词里：只能依据证据、每条事实标编号；事项对不上才整体不答，
细节没写到时先回答能确认的部分，再说明缺什么，不硬编。
"""
import hashlib
import json
import time

import requests

from app.core import config

SYSTEM = (
    "你是苏州市政务服务导办助手。只能依据下面给出的【证据】回答，不得使用证据以外的知识，"
    "不得编造材料名称、办理时限、电话和网址。\n"
    "回答要求：\n"
    "1. 第一句说清要办的事项名称和办理部门；\n"
    "2. 分点写：办理地点与时间、办理时限、申请材料（证据里有才写，没有就不写）；\n"
    "3. 每条事实后标引用编号，如 [1][2]，编号必须来自证据；\n"
    "4. 证据能确定事项、但问题中的某个细节（如领取期限、比例、具体天数）没有写到时，"
    "先写证据能确认的信息，再用一句话说明「指南未写明该细节」，不要编造，也不要整体拒答；"
    "只有连事项都对不上、或证据完全无法支持回答时，才返回 grounded=false，answer 留空；\n"
    "5. 证据里如果出现【通知公告】且和所问事项相关，必须在答案最后另起一段写"
    "「最新通知：……」，讲清变更内容并引用该条，不能让群众按旧指南准备材料。\n"
    '只输出 JSON：{"answer": "……", "citations": [1, 2], "grounded": true}'
)

TEMPLATE = "问题：{q}\n\n证据：\n{ev}"

REFUSAL_TEXT = (
    "这个问题超出了市级公开办事指南的范围，现有指南里没有能回答它的内容，"
    "系统不会硬编一个答案。建议拨打 12345 政务服务便民热线，"
    "或点「转人工」留言，由导办员协助。"
)

_CACHE = config.CACHE_DIR / "gen_cache.json"
PROMPT_VERSION = "v3-partial"   # 提示词改了必须换版本，否则旧缓存会把新逻辑挡掉


def _cache():
    if _CACHE.exists():
        try:
            return json.load(open(_CACHE, encoding="utf-8"))
        except json.JSONDecodeError:
            return {}
    return {}


def _save_cache(cache):
    config.CACHE_DIR.mkdir(parents=True, exist_ok=True)
    json.dump(cache, open(_CACHE, "w", encoding="utf-8"), ensure_ascii=False, indent=0)


def _post(messages, max_tokens=800, timeout=90, retries=3):
    if not config.LLM["api_key"]:
        raise RuntimeError("没有配置大模型 API Key（工程根目录 .env 或环境变量 LLM_API_KEY）")
    url = config.LLM["base_url"] + "/chat/completions"
    headers = {"Authorization": "Bearer " + config.LLM["api_key"],
               "Content-Type": "application/json"}
    body = {"model": config.LLM["model"], "messages": messages,
            "temperature": 0, "max_tokens": max_tokens,
            "response_format": {"type": "json_object"}}
    last = None
    for i in range(retries):
        try:
            r = requests.post(url, headers=headers, json=body, timeout=timeout)
            if r.status_code == 200:
                return r.json()["choices"][0]["message"]["content"]
            last = "HTTP %s: %s" % (r.status_code, r.text[:120])
            if r.status_code in (429, 500, 502, 503, 504):
                time.sleep(2 * (i + 1))
                continue
            break
        except Exception as e:                       # 网络抖动，重试
            last = "%s: %s" % (type(e).__name__, e)
            time.sleep(2 * (i + 1))
    raise RuntimeError("大模型调用失败：%s" % last)


def _parse(text):
    text = text.strip()
    if text.startswith("```"):
        text = text.split("```")[1]
        if text.startswith("json"):
            text = text[4:]
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return {"answer": text, "citations": [], "grounded": False, "parse_error": True}


def format_evidence(ev):
    lines = []
    for i, e in enumerate(ev, 1):
        lines.append("[%d] 事项：%s｜类型：%s｜部门：%s\n正文：%s"
                     % (i, e["item"], e["kind"], e["dept"], e["text"][:700]))
    return "\n\n".join(lines)


def generate(query, evidences, use_cache=True, max_tokens=800):
    """返回 {answer, citations, grounded, elapsed, cached}，citations 已过滤越界编号。"""
    key = hashlib.sha1((PROMPT_VERSION + "||" + query + "||" +
                        "||".join(e["text"] for e in evidences)).encode("utf-8")).hexdigest()
    cache = _cache() if use_cache else {}
    if key in cache:
        out = dict(cache[key])
        out["cached"] = True
        out["elapsed"] = 0.0
        return out

    prompt = TEMPLATE.format(q=query, ev=format_evidence(evidences))
    t0 = time.time()
    raw = _post([{"role": "system", "content": SYSTEM},
                 {"role": "user", "content": prompt}], max_tokens=max_tokens)
    out = _parse(raw)
    out["elapsed"] = round(time.time() - t0, 2)
    out["cached"] = False
    out.setdefault("answer", "")
    out.setdefault("grounded", bool(out.get("answer")))
    out["citations"] = [c for c in (out.get("citations") or [])
                        if isinstance(c, int) and 1 <= c <= len(evidences)]
    if use_cache:
        cache[key] = {k: out[k] for k in ("answer", "citations", "grounded")}
        _save_cache(cache)
    return out