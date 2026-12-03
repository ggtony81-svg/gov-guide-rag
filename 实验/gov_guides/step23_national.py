"""第三条路：国家政务服务平台的 robots 与事项页结构。"""
import time

import requests

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124.0 Safari/537.36"}
BASE = "https://gjzwfw.www.gov.cn"

for path in ("/robots.txt", "/"):
    try:
        r = requests.get(BASE + path, headers=UA, timeout=15, allow_redirects=True)
        print(path, r.status_code, len(r.content), r.url)
        if path == "/robots.txt":
            print(r.text[:400])
        else:
            r.encoding = r.apparent_encoding or "utf-8"
            import re

            t = r.text
            print("title:", re.findall(r"<title>(.*?)</title>", t)[:1])
            print("含'办事指南':", t.count("办事指南"), " 含'事项':", t.count("事项"))
    except Exception as e:
        print(path, "ERR", type(e).__name__, e)
    time.sleep(1)