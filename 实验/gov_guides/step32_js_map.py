"""确认 webId 与江苏 13 个设区市的对应关系。"""
import re
import time

import requests

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124.0 Safari/537.36"}
BASE = "https://www.jszwfw.gov.cn"
CITIES = ["南京", "无锡", "徐州", "常州", "苏州", "南通", "连云港", "淮安",
          "盐城", "扬州", "镇江", "泰州", "宿迁", "省级", "省本级"]

s = requests.Session()
s.headers.update(UA)

for wid in range(1, 15):
    hits = {}
    for path in (f"/jszwfw/bscx/itemlist/gr.do?webId={wid}",
                 f"/jszwfw/bscx/itemlist/grshow.do?webId={wid}"):
        try:
            r = s.get(BASE + path, timeout=15)
            if r.status_code != 200:
                continue
            r.encoding = r.apparent_encoding or "utf-8"
            t = r.text
            for c in CITIES:
                n = t.count(c)
                if n:
                    hits[c] = hits.get(c, 0) + n
            if hits:
                break
        except Exception:
            pass
    top = sorted(hits.items(), key=lambda x: -x[1])[:3]
    print(f"webId={wid:2d} -> {top}")
    time.sleep(0.6)