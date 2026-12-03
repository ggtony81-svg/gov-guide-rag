"""江苏 13 市：webId 映射 + 高频关键词事项数。"""
import time

import requests

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124.0 Safari/537.36"}
BASE = "https://www.jszwfw.gov.cn"
API = BASE + "/jszwfw/bscx/itemlist/grshowtype.do"
CODE = {"320100": "南京", "320200": "无锡", "320300": "徐州", "320400": "常州",
        "320500": "苏州", "320600": "南通", "320700": "连云港", "320800": "淮安",
        "320900": "盐城", "321000": "扬州", "321100": "镇江", "321200": "泰州",
        "321300": "宿迁", "320000": "省级"}
KW = ["社保", "医保", "公积金", "户口", "出入境", "营业执照"]

s = requests.Session()
s.headers.update(UA)
H = {"X-Requested-With": "XMLHttpRequest", "Referer": BASE + "/"}


def q(wid, word="", pageno=1):
    r = s.post(API, data={"webId": str(wid), "themid": "", "deptid": "", "word": word,
                          "pageno": str(pageno), "pagesize": "13"}, timeout=25, headers=H)
    return r.json().get("params", {})


print("webId | 城市 | 事项总数 | " + " | ".join(KW))
for wid in range(1, 15):
    p = q(wid)
    city = "?"
    for it in p.get("list", [])[:5]:
        for son in (it.get("sonList") or [])[:1]:
            code = (son.get("areacode") or "")[:6]
            if code in CODE:
                city = CODE[code]
                break
        if city != "?":
            break
    counts = []
    for kw in KW:
        counts.append(q(wid, kw).get("listcount"))
        time.sleep(0.3)
    print(f"{wid:2d} | {city} | {p.get('listcount')} | " + " | ".join(str(c) for c in counts))
    time.sleep(0.4)