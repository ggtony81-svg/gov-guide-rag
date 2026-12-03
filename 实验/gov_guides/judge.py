"""LLM 可回答性判定：看候选指南能不能真正回答问题。

只依赖三条候选，不给全量事项表——模拟真实场景里模型只能看到召回结果。
"""
import hashlib
import json
import os
import time

import requests

HERE = os.path.dirname(os.path.abspath(__file__))
ENV = os.path.join(HERE, ".env")
CACHE = r"E:\毕业设计\data\gold\judge_cache.json"

SYSTEM = (
    "你是苏州市政务服务导办助手。给你一个市民的问题和若干候选办事指南片段，"
    "判断这些候选里有没有能真正回答该问题的。\n"
    "注意：事项名称相近不等于能回答。例如「宣布护照和其他出境入境证件作废」"
    "不能回答「护照怎么办」；「购买自住住房提取住房公积金」不能回答"
    "「公积金能用来付房租吗」。\n"
    "只输出 JSON，不要解释。"
)

TEMPLATE = (
    "问题：{q}\n\n候选：\n{cands}\n\n"
    '输出 JSON：{{"can_answer": true 或 false, "choice": 编号或 null, '
    '"reason": "不超过30字"}}'
)


def _load_env():
    env = {}
    if os.path.exists(ENV):
        for line in open(ENV, encoding="utf-8"):
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                env[k.strip()] = v.strip()
    for k in ("LLM_BASE_URL", "LLM_MODEL", "LLM_API_KEY"):
        env.setdefault(k, os.environ.get(k, ""))
    return env


_ENV = _load_env()


def _cache_key(query, cands, attempt):
    raw = query + "|" + "|".join(c["item"] for c in cands) + f"|{attempt}"
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()


def _post(messages, timeout=60, retries=3):
    url = _ENV["LLM_BASE_URL"].rstrip("/") + "/chat/completions"
    headers = {"Authorization": f"Bearer {_ENV['LLM_API_KEY']}",
               "Content-Type": "application/json"}
    body = {"model": _ENV["LLM_MODEL"], "messages": messages,
            "temperature": 0, "max_tokens": 300,
            "response_format": {"type": "json_object"}}
    last = None
    for i in range(retries):
        try:
            r = requests.post(url, headers=headers, json=body, timeout=timeout)
            if r.status_code == 200:
                return r.json()["choices"][0]["message"]["content"]
            last = f"HTTP {r.status_code}: {r.text[:120]}"
            if r.status_code in (429, 500, 502, 503, 504):
                time.sleep(2 * (i + 1))
                continue
            break
        except Exception as e:  # 网络抖动
            last = f"{type(e).__name__}: {e}"
            time.sleep(2 * (i + 1))
    raise RuntimeError(f"LLM 调用失败: {last}")


def _parse(text):
    text = text.strip()
    if text.startswith("```"):
        text = text.split("```")[1]
        text = text[4:] if text.startswith("json") else text
    try:
        d = json.loads(text)
    except json.JSONDecodeError:
        return {"can_answer": None, "choice": None, "reason": f"解析失败:{text[:40]}"}
    can = d.get("can_answer")
    if isinstance(can, str):
        can = can.lower() in ("true", "yes", "是")
    return {"can_answer": bool(can), "choice": d.get("choice"),
            "reason": str(d.get("reason", ""))[:60]}


def judge(query, candidates, attempt=0, use_cache=True):
    """candidates: [{"item":..., "text":...}]，返回 {can_answer, choice, reason}。"""
    return _judge(query, candidates, SYSTEM, TEMPLATE, attempt, use_cache)


# ---------- v2：按事项聚合内容，口径放宽 ----------

SYSTEM2 = (
    "你是苏州市政务服务导办助手。给你一个市民的问题和若干候选办事事项，"
    "判断候选里有没有市民要办的那件事。\n"
    "判断标准：只要候选事项就是市民问的这件事（例如「公积金缴存证明在哪开」对应"
    "「出具贷款职工住房公积金缴存使用证明」），就判 can_answer=true；"
    "指南里没写到的细节（比如具体天数、比例）不算不能回答，可以在 reason 里注明。\n"
    "只有当候选事项根本不是市民问的那件事时才判 false，例如「宣布护照作废」"
    "不能回答「护照怎么办」。\n"
    "只输出 JSON，不要解释。"
)

TEMPLATE2 = (
    "问题：{q}\n\n候选事项：\n{cands}\n\n"
    '输出 JSON：{{"can_answer": true 或 false, "choice": 编号或 null, '
    '"reason": "不超过30字"}}'
)


def judge_v2(query, candidates, attempt=0, use_cache=True):
    return _judge(query, candidates, SYSTEM2, TEMPLATE2, attempt, use_cache)


def _judge(query, candidates, system, template, attempt, use_cache):
    cache = json.load(open(CACHE, encoding="utf-8")) if os.path.exists(CACHE) else {}
    key = _cache_key(query, candidates, attempt) + ("|v2" if system is SYSTEM2 else "")
    if use_cache and key in cache:
        return cache[key]

    lines = []
    for i, c in enumerate(candidates, 1):
        lines.append(f"{i}. {c['item']}\n   内容：{c['text'][:400]}")
    content = template.format(q=query, cands="\n".join(lines))
    raw = _post([{"role": "system", "content": system},
                 {"role": "user", "content": content}])
    out = _parse(raw)
    out["raw"] = raw[:200]
    cache[key] = out
    os.makedirs(os.path.dirname(CACHE), exist_ok=True)
    json.dump(cache, open(CACHE, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return out


if __name__ == "__main__":
    demo = [
        {"item": "宣布护照和其他出境入境证件作废", "text": "受理条件：护照遗失、被盗或者损毁。"},
        {"item": "外国人护照报失证明", "text": "受理条件：外国人在苏州遗失护照。"},
    ]
    print(json.dumps(judge("护照怎么办", demo), ensure_ascii=False, indent=1))