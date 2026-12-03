"""给公共服务类事项（无 ywcode）找指南入口。"""
import re
import time

import requests

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124.0 Safari/537.36"}
BASE = "https://www.jszwfw.gov.cn"
s = requests.Session()
s.headers.update(UA)


def probe(url, tries=3):
    for _ in range(tries):
        try:
            r = s.get(url, timeout=25)
        except Exception as e:
            return f"ERR {type(e).__name__}"
        if len(r.content) > 3000:
            r.encoding = r.apparent_encoding or "utf-8"
            m = re.search(r"<title>(.*?)</title>", r.text, re.S)
            title = m.group(1).strip()[:24] if m else "-"
            return f"{r.status_code} {len(r.content)} {title} 条件={'受理条件' in r.text}"
        time.sleep(2)
    return f"{r.status_code} {len(r.content)} (challenge/404)"


# 普通护照签发（市级） 的 list 记录
import json
rows = [json.loads(l) for l in open(r"E:\毕业设计\data\gov_guides\jiangsu_suzhou.jsonl", encoding="utf-8")]
it = next(r for r in rows if "普通护照签发" in r["task_name"])
print("样本:", it["task_name"], it["task_code"], it["catalog_code"], it["task_type"])

c, cat = it["task_code"], it["catalog_code"]
tests = [
    ("showDetail ql_inf=code k20",
     f"{BASE}/jszwfw/publicservice/itemlist/showDetail.do?webId=3&iddept_ql_inf={c}&ql_kind=20"),
    ("showDetail ql_inf=catalog k20",
     f"{BASE}/jszwfw/publicservice/itemlist/showDetail.do?webId=3&iddept_ql_inf={cat}&ql_kind=20"),
    ("showDetail yw_inf=code k20",
     f"{BASE}/jszwfw/publicservice/itemlist/showDetail.do?webId=3&iddept_yw_inf={c}&ql_kind=20"),
    ("bszn ql_inf=code k20",
     f"{BASE}/jszwfw/bscx/itemlist/bszn.do?webId=3&iddept_ql_inf={c}&ql_kind=20"),
    ("bszn ql_inf=cat k20",
     f"{BASE}/jszwfw/bscx/itemlist/bszn.do?webId=3&iddept_ql_inf={cat}&ql_kind=20"),
    ("bszn yw_inf=code k20",
     f"{BASE}/jszwfw/bscx/itemlist/bszn.do?webId=3&iddept_yw_inf={c}&ql_kind=20"),
]
for label, u in tests:
    print(f"  {label:28s} {probe(u)}")