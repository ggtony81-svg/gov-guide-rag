"""苏州：找到事项详情页 URL 规则，并实测一个苏州事项的字段完整性。"""
import json
import re
import time

import requests

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124.0 Safari/537.36"}
BASE = "https://www.jszwfw.gov.cn"
s = requests.Session()
s.headers.update(UA)

# 1) 列表页里的 JS，看详情页怎么拼
r = s.get(BASE + "/jszwfw/bscx/itemlist/gr_index.do?webId=3&themid=allzt&deptid=", timeout=20)
r.encoding = r.apparent_encoding or "utf-8"
t = r.text
print("list page chars:", len(t), "| bszn.do 出现:", t.count("bszn.do"), "| showDetail 出现:", t.count("showDetail.do"))
for m in list(re.finditer(r"bszn\.do", t))[:3]:
    print("  ctx:", re.sub(r"\s+", " ", t[max(0, m.start() - 200): m.start() + 120])[-260:])

# 2) 取苏州一个人社事项，猜详情 URL
rows = [json.loads(l) for l in open(r"E:\毕业设计\data\gov_guides\jiangsu_suzhou.jsonl", encoding="utf-8")]
target = next(r for r in rows if "失业保险金申领" in (r["task_name"] or ""))
print("\n目标事项:", target["task_name"], "| task_code:", target["task_code"], "| rowguid:", target["rowguid"])
print("dept:", target["dept_name"], "| areacode:", target["areacode"])

candidates = [
    f"{BASE}/jszwfw/bscx/itemlist/bszn.do?webId=3&iddept_yw_inf={target['task_code']}&ql_kind=07&iddept_ql_inf={target['task_code']}",
    f"{BASE}/jszwfw/bscx/itemlist/bszn.do?webId=3&iddept_ql_inf={target['task_code']}&ql_kind=07",
]
for u in candidates:
    try:
        rr = s.get(u, timeout=20)
        rr.encoding = rr.apparent_encoding or "utf-8"
        tt = rr.text
        m = re.search(r"<title>(.*?)</title>", tt, re.S)
        print(f"\n{rr.status_code} {len(tt)} bytes | title={m.group(1).strip()[:40] if m else '-'}")
        for kw in ("受理条件", "办理材料", "承诺办结时限", "办理地点", "咨询方式", "办理形式"):
            print(f"   {kw}: {'有' if kw in tt else '无'}")
    except Exception as e:
        print("ERR", e)
    time.sleep(0.5)