"""带引用生成 + 拒答话术。只用任务书里的「大语言模型 API」，不额外装 SDK。

调用方式与 judge.py 一致：OpenAI 兼容的 /chat/completions。
"""
import json
import os
import time

import requests

HERE = os.path.dirname(os.path.abspath(__file__))
ENV = os.path.join(os.path.dirname(HERE), "gov_guides", ".env")

SYSTEM = (
    "你是苏州市政务服务导办助手。只能依据下面给出的【证据】回答，不得使用证据以外的知识，"
    "不得编造材料名称、办理时限、电话和网址。\n"
    "回答要求：\n"
    "1. 第一句说清要办的事项名称和办理部门；\n"
    "2. 分点写：办理地点与时间、办理时限、申请材料（证据里有才写，没有就不写）；\n"
    "3. 每条事实后标引用编号，如 [1][2]，编号必须来自证据；\n"
    "4. 证据不足以回答就 grounded=false，answer 留空，不要猜；\n"
    "5. 证据里如果出现【通知公告】且和所问事项相关，必须在答案最后另起一段写"
    "「最新通知：……」，讲清变更内容并引用该条，不能让群众按旧指南准备材料。\n"
    '只输出 JSON：{"answer": "……", "citations": [1, 2], "grounded": true}'
)

TEMPLATE = "问题：{q}\n\n证据：\n{ev}"

REFUSE = ("这个问题超出了苏州市本级公开办事指南的范围，现有指南里没有能回答它的内容，"
          "系统不会硬编一个答案。建议拨打 12345 政务服务便民热线，或点「转人工」由导办员协助。")


def _load_env():
    env = {}
    if os.path.exists(ENV):
        with open(ENV, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    env[k.strip()] = v.strip()
    for k in ("LLM_BASE_URL", "LLM_MODEL", "LLM_API_KEY"):
        env.setdefault(k, os.environ.get(k, ""))
    return env


ENV_DICT = _load_env()


def _post(messages, max_tokens=700, timeout=90, retries=3):
    url = ENV_DICT["LLM_BASE_URL"].rstrip("/") + "/chat/completions"
    headers = {"Authorization": "Bearer " + ENV_DICT["LLM_API_KEY"],
               "Content-Type": "application/json"}
    body = {"model": ENV_DICT["LLM_MODEL"], "messages": messages,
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
        except Exception as e:  # 网络抖动
            last = "%s: %s" % (type(e).__name__, e)
            time.sleep(2 * (i + 1))
    raise RuntimeError("LLM 调用失败: %s" % last)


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
        head = "[%d] 事项：%s｜类型：%s｜部门：%s" % (i, e["item"], e["kind"], e["dept"])
        lines.append(head + "\n正文：" + e["text"][:700])
    return "\n\n".join(lines)


def generate(query, evidences, max_tokens=800):
    """返回 {answer, citations, grounded, elapsed, raw}。"""
    prompt = TEMPLATE.format(q=query, ev=format_evidence(evidences))
    t0 = time.time()
    raw = _post([{"role": "system", "content": SYSTEM},
                 {"role": "user", "content": prompt}], max_tokens=max_tokens)
    out = _parse(raw)
    out["elapsed"] = time.time() - t0
    out["raw"] = raw[:300]
    out.setdefault("citations", [])
    out.setdefault("grounded", bool(out.get("answer")))
    return out
