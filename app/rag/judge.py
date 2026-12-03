"""可回答性判定（judge v2）：问「候选里有没有市民要办的那件事」。

为什么不用分数阈值：11/01 实测可答与不可答的 top1 分数区间重叠（4.6–11.5 vs 0–40），
阈值分不开；改让大模型看候选事项名判断，正确拒 12/12、误拒 2/52（11/07 定稿）。
口径是「事项对不对得上」，不是「指南写没写全」——细节缺失不算不能答。
"""
import hashlib
import json
import time

import requests

from app.core import config

SYSTEM = (
    "你是苏州市政务服务导办助手。给你一个市民的问题和若干候选办事事项，"
    "判断候选里有没有市民要办的那件事。\n"
    "判断标准：只要候选事项就是市民问的这件事（例如「公积金缴存证明在哪开」对应"
    "「出具贷款职工住房公积金缴存使用证明」），就判 can_answer=true；"
    "指南里没写到的细节（比如具体天数、比例）不算不能回答，可以在 reason 里注明。\n"
    "只有当候选事项根本不是市民问的那件事时才判 false，例如「宣布护照作废」"
    "不能回答「护照怎么办」。\n"
    "只输出 JSON，不要解释。"
)

TEMPLATE = (
    "问题：{q}\n\n候选事项：\n{cands}\n\n"
    '输出 JSON：{{"can_answer": true 或 false, "choice": 编号或 null, '
    '"reason": "不超过30字"}}'
)

_CACHE = config.CACHE_DIR / "judge_cache.json"


def _post(messages, timeout=60, retries=3):
    if not config.LLM["api_key"]:
        raise RuntimeError("没有配置大模型 API Key")
    url = config.LLM["base_url"] + "/chat/completions"
    headers = {"Authorization": "Bearer " + config.LLM["api_key"],
               "Content-Type": "application/json"}
    body = {"model": config.LLM["model"], "messages": messages,
            "temperature": 0, "max_tokens": 300,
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
        except Exception as e:
            last = "%s: %s" % (type(e).__name__, e)
            time.sleep(2 * (i + 1))
    raise RuntimeError("判定调用失败：%s" % last)


def _parse(text):
    text = text.strip()
    if text.startswith("```"):
        text = text.split("```")[1]
        text = text[4:] if text.startswith("json") else text
    try:
        d = json.loads(text)
    except json.JSONDecodeError:
        return {"can_answer": False, "choice": None, "reason": "判定结果解析失败"}
    can = d.get("can_answer")
    if isinstance(can, str):
        can = can.lower() in ("true", "yes", "是")
    choice = d.get("choice")
    return {"can_answer": bool(can), "choice": choice,
            "reason": str(d.get("reason", ""))[:60]}


def _cache_key(query, candidates):
    raw = query + "|" + "|".join(c["item"] for c in candidates)
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()


def judge(query, candidates, use_cache=True):
    """candidates: [{"item":..., "text":...}]，返回 {can_answer, choice, reason}。"""
    if not candidates:
        return {"can_answer": False, "choice": None, "reason": "没有召回候选"}

    cache = {}
    if use_cache and _CACHE.exists():
        try:
            cache = json.load(open(_CACHE, encoding="utf-8"))
        except json.JSONDecodeError:
            cache = {}
    key = _cache_key(query, candidates)
    if use_cache and key in cache:
        return dict(cache[key], cached=True)

    lines = []
    for i, c in enumerate(candidates, 1):
        lines.append("%d. %s\n   内容：%s" % (i, c["item"], c["text"][:400]))
    raw = _post([{"role": "system", "content": SYSTEM},
                 {"role": "user", "content": TEMPLATE.format(q=query, cands="\n".join(lines))}])
    out = _parse(raw)
    out["cached"] = False
    if use_cache:
        cache[key] = {k: out[k] for k in ("can_answer", "choice", "reason")}
        config.CACHE_DIR.mkdir(parents=True, exist_ok=True)
        json.dump(cache, open(_CACHE, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    return out