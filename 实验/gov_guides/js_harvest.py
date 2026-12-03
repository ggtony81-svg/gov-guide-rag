"""批量抓苏州高频事项的办事指南，落成 JSONL。"""
import json
import os
import re
import time

import requests

from js_parse import parse

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124.0 Safari/537.36"}
BASE = "https://www.jszwfw.gov.cn"
OUT = r"E:\毕业设计\data\gov_guides\jiangsu_suzhou\guides.jsonl"
os.makedirs(os.path.dirname(OUT), exist_ok=True)

s = requests.Session()
s.headers.update(UA)

rows = [json.loads(l) for l in open(r"E:\毕业设计\data\gov_guides\jiangsu_suzhou.jsonl", encoding="utf-8")]


def take(pat, limit, name_pat=None):
    out = []
    for r in rows:
        if not re.search(pat, r["dept_name"] or ""):
            continue
        if name_pat and not re.search(name_pat, r["task_name"] or ""):
            continue
        if r["task_code"] in {x["task_code"] for x in out}:
            continue
        out.append(r)
        if len(out) >= limit:
            break
    return out


targets = (
    take("人力资源|社会保障", 30)
    + take("医疗保障", 14)
    + take("公积金", 12)
    + take("公安", 20)
    + take("市场监督|行政审批", 14, r"登记|执照|开户|注销|备案")
    + take("卫生健康|民政|教育|交通运输", 16)
)
# 去重（同一 task_code 只留一次）
_seen, uniq = set(), []
for t in targets:
    if t["task_code"] in _seen:
        continue
    _seen.add(t["task_code"])
    uniq.append(t)
targets = uniq[:90]

print("候选事项:", len(targets))
recs, fails = [], 0
for i, it in enumerate(targets, 1):
    url = f"{BASE}/jszwfw/bscx/itemlist/bszn.do?webId=3&iddept_ql_inf={it['task_code']}&ql_kind=07"
    try:
        r = s.get(url, timeout=25)
        r.encoding = r.apparent_encoding or "utf-8"
        d = parse(r.text, it["task_code"])
    except Exception as e:
        fails += 1
        print(f"  ! {it['task_name'][:20]} {type(e).__name__}")
        continue
    if not d.get("事项名称"):
        fails += 1
        continue
    d.update({"url": url, "webId": "3", "task_code": it["task_code"],
              "parent_task": it.get("parent"), "fetch_date": "2026-11-01"})
    recs.append(d)
    if i % 15 == 0:
        print(f"  {i}/{len(targets)} ok={len(recs)}")
    time.sleep(0.5)

with open(OUT, "w", encoding="utf-8") as fp:
    for d in recs:
        d.pop("_text", None)
        fp.write(json.dumps(d, ensure_ascii=False) + "\n")

print("落盘:", len(recs), "失败:", fails, "->", OUT)
cov = {
    "受理条件": sum(1 for d in recs if d.get("受理条件")),
    "申请材料": sum(1 for d in recs if d.get("申请材料")),
    "办理流程": sum(1 for d in recs if d.get("办理流程")),
    "承诺时限": sum(1 for d in recs if d.get("承诺办结时限")),
    "办理地点": sum(1 for d in recs if d.get("办理地点")),
    "咨询电话": sum(1 for d in recs if d.get("咨询方式")),
}
print("字段覆盖:", cov)