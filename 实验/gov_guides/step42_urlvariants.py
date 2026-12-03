"""测 12 位编码事项的详情页正确入口。"""
import re
import time

import requests

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124.0 Safari/537.36"}
BASE = "https://www.jszwfw.gov.cn"
s = requests.Session()
s.headers.update(UA)


def get(url, tries=4):
    for _ in range(tries):
        r = s.get(url, timeout=25)
        if len(r.content) > 3000:
            return r
        time.sleep(2)
    return r


codes = ["322014323011", "322036008002", "002014104001"]
variants = [
    (BASE + "/jszwfw/bscx/itemlist/bszn.do?webId=3&iddept_ql_inf={c}&ql_kind=07", "bszn/ql_inf/07"),
    (BASE + "/jszwfw/bscx/itemlist/bszn.do?webId=3&iddept_yw_inf={c}&ql_kind=07&iddept_ql_inf={c}", "bszn/yw+ql/07"),
    (BASE + "/jszwfw/publicservice/itemlist/showDetail.do?webId=3&iddept_ql_inf={c}&ql_kind=07", "showDetail/07"),
    (BASE + "/jszwfw/bscx/itemlist/bszn.do?webId=3&iddept_ql_inf={c}&ql_kind=10", "bszn/ql_inf/10"),
]
for c in codes:
    print("==", c)
    for tpl, label in variants:
        u = tpl.format(c=c)
        try:
            r = get(u)
            r.encoding = r.apparent_encoding or "utf-8"
            m = re.search(r"<title>(.*?)</title>", r.text, re.S)
            title = m.group(1).strip()[:26] if m else "-"
            print(f"   {label:16s} {r.status_code} {len(r.content):6d} {title}")
        except Exception as e:
            print(f"   {label:16s} ERR {type(e).__name__}")