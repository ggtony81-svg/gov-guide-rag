"""把某个市的事项列表全量翻页抓下来，按实施机关归类。"""
import json
import os
import sys
import time

import requests

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124.0 Safari/537.36"}
BASE = "https://www.jszwfw.gov.cn"
API = BASE + "/jszwfw/bscx/itemlist/grshowtype.do"
H = {"X-Requested-With": "XMLHttpRequest", "Referer": BASE + "/"}

WID = sys.argv[1] if len(sys.argv) > 1 else "3"
CITY = sys.argv[2] if len(sys.argv) > 2 else "suzhou"
OUT = os.path.join(r"E:\毕业设计\data\gov_guides", f"jiangsu_{CITY}.jsonl")

s = requests.Session()
s.headers.update(UA)


def page(pageno):
    r = s.post(API, data={"webId": WID, "themid": "", "deptid": "", "word": "",
                          "pageno": str(pageno), "pagesize": "13"}, timeout=25, headers=H)
    return r.json().get("params", {})


first = page(1)
total = first.get("pagenum", 1)
print("pagenum:", total, "listcount:", first.get("listcount"))

seen = {}
for pn in range(1, total + 1):
    p = first if pn == 1 else page(pn)
    for it in p.get("list", []):
        for son in (it.get("sonList") or []):
            key = son.get("task_code") or son.get("rowguid")
            if key in seen:
                continue
            seen[key] = {
                "task_name": son.get("task_name") or it.get("task_name"),
                "dept_name": son.get("dept_name"),
                "areacode": son.get("areacode"),
                "task_code": son.get("task_code"),
                "ywcode": son.get("ywcode") or it.get("ywcode"),
                "task_type": son.get("task_type") or it.get("task_type"),
                "catalog_code": son.get("catalog_code") or it.get("catalog_code"),
                "rowguid": son.get("rowguid"),
                "parent": it.get("task_name"),
            }
    if pn % 10 == 0:
        print(f"  page {pn}/{total} items={len(seen)}")
    time.sleep(0.35)

with open(OUT, "w", encoding="utf-8") as fp:
    for v in seen.values():
        fp.write(json.dumps(v, ensure_ascii=False) + "\n")
print("saved", len(seen), "->", OUT)

from collections import Counter

c = Counter((v["dept_name"] or "?")[:18] for v in seen.values())
for dept, n in c.most_common(12):
    print(f"  {n:4d} {dept}")