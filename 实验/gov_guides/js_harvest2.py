"""按 selection.jsonl 抓详情，写成 guides.jsonl。"""
import json
import os
import time

import requests

from js_parse import parse

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124.0 Safari/537.36"}
BASE = "https://www.jszwfw.gov.cn"
OUT = r"E:\毕业设计\data\gov_guides\jiangsu_suzhou\guides.jsonl"
SEL = r"E:\毕业设计\data\gov_guides\jiangsu_suzhou\selection.jsonl"

s = requests.Session()
s.headers.update(UA)

items = [json.loads(l) for l in open(SEL, encoding="utf-8")]
print("待抓:", len(items))

def fetch(url, tries=4):
    last = None
    for k in range(tries):
        r = s.get(url, timeout=25)
        last = r
        if len(r.content) > 3000:
            r.encoding = r.apparent_encoding or "utf-8"
            return r
        time.sleep(2 + k)
    return last


recs, fails = [], 0
for i, it in enumerate(items, 1):
    yw = it.get("ywcode") or ""
    tt = it.get("task_type") or "01"
    tc = it["task_code"]
    url = (f"{BASE}/jszwfw/bscx/itemlist/bszn.do?webId=3&iddept_yw_inf={yw}"
           f"&ql_kind={tt}&iddept_ql_inf={tc}") if yw else (
           f"{BASE}/jszwfw/bscx/itemlist/bszn.do?webId=3&iddept_ql_inf={tc}&ql_kind={tt}")
    try:
        r = fetch(url)
        d = parse(r.text, it["task_code"])
    except Exception as e:
        fails += 1
        print(f"  ! {it['task_name'][:20]} {type(e).__name__}")
        continue
    d.update({"url": url, "webId": "3", "task_code": it["task_code"],
              "cat": it.get("cat", ""), "list_name": it["task_name"],
              "fetch_date": "2026-11-01"})
    recs.append(d)
    if i % 10 == 0:
        print(f"  {i}/{len(items)} ok={len(recs)}")
    time.sleep(0.6)

with open(OUT, "w", encoding="utf-8") as fp:
    for d in recs:
        d.pop("_text", None)
        fp.write(json.dumps(d, ensure_ascii=False) + "\n")

cov = {
    "受理条件": sum(1 for d in recs if d.get("受理条件")),
    "申请材料": sum(1 for d in recs if d.get("申请材料")),
    "办理流程": sum(1 for d in recs if d.get("办理流程")),
    "承诺时限": sum(1 for d in recs if d.get("承诺办结时限")),
    "办理地点": sum(1 for d in recs if d.get("办理地点")),
    "咨询电话": sum(1 for d in recs if d.get("咨询方式")),
}
print("落盘:", len(recs), "失败:", fails)
print("字段覆盖:", cov)