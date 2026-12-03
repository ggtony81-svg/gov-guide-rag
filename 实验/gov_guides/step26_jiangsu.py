"""亲手复核江苏政务服务网：robots、详情页字段、列表接口。"""
import json
import re

import requests

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124.0 Safari/537.36"}
BASE = "https://www.jszwfw.gov.cn"

s = requests.Session()
s.headers.update(UA)

# 1. robots
r = s.get(BASE + "/robots.txt", timeout=15, allow_redirects=False)
print("robots status:", r.status_code, "| location:", r.headers.get("Location"))

# 2. 详情页
url = (BASE + "/jszwfw/bscx/itemlist/bszn.do?webId=1"
       "&iddept_yw_inf=113200000140003784232070600600001"
       "&ql_kind=07&iddept_ql_inf=1132000001400037842320706006000")
r = s.get(url, timeout=20)
print("detail status:", r.status_code, "bytes:", len(r.content))
r.encoding = r.apparent_encoding or "utf-8"
t = r.text
for kw in ("受理条件", "办理材料", "法定办结时限", "承诺办结时限", "办理地点", "咨询方式", "办理形式", "事项名称"):
    print(f"  {kw}: {'有' if kw in t else '无'}")
m = re.search(r"<title>(.*?)</title>", t, re.S)
print("  title:", m.group(1).strip()[:60] if m else "-")

# 3. 列表接口（猜参数）
api = BASE + "/jszwfw/bscx/itemlist/grshowtype.do"
payload = {"webId": "1", "themid": "", "deptid": "", "word": "", "pageno": "1", "pagesize": "13"}
r = s.post(api, data=payload, timeout=20,
           headers={"X-Requested-With": "XMLHttpRequest", "Referer": BASE + "/"})
print("list api status:", r.status_code, "bytes:", len(r.content), "ctype:", r.headers.get("Content-Type"))
body = r.text[:600]
print("  body:", body.replace("\n", " ")[:500])
try:
    j = r.json()
    print("  json keys:", list(j)[:10])
    for k in ("listcount", "data", "result"):
        if k in j:
            v = j[k]
            print(f"  {k}:", str(v)[:200])
except Exception as e:
    print("  not json:", e)