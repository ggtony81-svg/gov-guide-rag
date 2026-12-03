"""江苏：webId 与 13 个设区市的映射，以及按关键词数事项。"""
import re
import time

import requests

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124.0 Safari/537.36"}
BASE = "https://www.jszwfw.gov.cn"
s = requests.Session()
s.headers.update(UA)

r = s.get(BASE + "/", timeout=20)
r.encoding = r.apparent_encoding or "utf-8"
t = r.text
print("home chars:", len(t))

# 找 webId= 附近的文字
pairs = {}
for m in re.finditer(r"webId=(\d+)", t):
    seg = t[max(0, m.start() - 200): m.start() + 200]
    seg = re.sub(r"<[^>]+>", " ", seg)
    seg = re.sub(r"\s+", " ", seg)
    pairs.setdefault(m.group(1), seg[:80])
for k in sorted(pairs, key=int):
    print(f"  webId={k}: {pairs[k]}")

# 直接试 webId 1..14 的列表接口，看有没有地区信息
API = BASE + "/jszwfw/bscx/itemlist/grshowtype.do"
print("\n--- 各 webId 的 listcount ---")
for wid in range(1, 15):
    try:
        r = s.post(API, data={"webId": str(wid), "themid": "", "deptid": "", "word": "",
                              "pageno": "1", "pagesize": "13"}, timeout=20,
                   headers={"X-Requested-With": "XMLHttpRequest", "Referer": BASE + "/"})
        j = r.json()
        p = j.get("params", {})
        print(f"  webId={wid:2d} listcount={p.get('listcount')} pagenum={p.get('pagenum')}")
    except Exception as e:
        print(f"  webId={wid:2d} ERR {type(e).__name__}")
    time.sleep(0.5)