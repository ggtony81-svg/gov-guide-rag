"""摸清江苏列表接口：webId 对应哪个地市、返回结构长什么样。"""
import json
import re

import requests

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124.0 Safari/537.36"}
BASE = "https://www.jszwfw.gov.cn"
s = requests.Session()
s.headers.update(UA)

API = BASE + "/jszwfw/bscx/itemlist/grshowtype.do"


def query(webid, pageno=1, word=""):
    payload = {"webId": str(webid), "themid": "", "deptid": "", "word": word,
               "pageno": str(pageno), "pagesize": "13"}
    r = s.post(API, data=payload, timeout=25,
               headers={"X-Requested-With": "XMLHttpRequest", "Referer": BASE + "/"})
    return r.json()


j = query(1)
params = j.get("params", {})
print("params keys:", list(params)[:20])
for k in params:
    v = params[k]
    print(f"  {k}: {str(v)[:120]}")

# 找条目数组
for k, v in params.items():
    if isinstance(v, list) and v and isinstance(v[0], dict):
        print(f"\n--- {k} 示例 ---")
        print(json.dumps(v[0], ensure_ascii=False)[:600])
        print("条数:", len(v))