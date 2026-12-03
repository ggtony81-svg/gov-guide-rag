"""江苏首页里找设区市链接，确认 webId 映射。"""
import re

import requests

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124.0 Safari/537.36"}
BASE = "https://www.jszwfw.gov.cn"
s = requests.Session()
s.headers.update(UA)
r = s.get(BASE + "/", timeout=20)
r.encoding = r.apparent_encoding or "utf-8"
t = r.text

for city in ("南京", "苏州", "无锡", "宿迁"):
    idxs = [m.start() for m in re.finditer(city, t)][:3]
    for i in idxs:
        seg = t[max(0, i - 260): i + 120]
        seg = re.sub(r"\s+", " ", seg)
        print(f"[{city}] ...{seg[-300:]}")
        print()
print("含 webId 的片段数:", len(re.findall(r"webId=\d+", t)))
print("设区市出现:", t.count("设区市"))