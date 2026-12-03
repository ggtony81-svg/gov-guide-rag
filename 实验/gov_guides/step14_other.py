"""测其它区县站点是否也支持 search.jsp?pn=&keywords= 站内搜索。"""
import re
import time
from urllib.parse import quote

from crawl import Fetcher, is_challenge, strip_tags


def dbl(s):
    return quote(quote(s, safe=""), safe="")


SITES = {
    "襄都区": "https://www.xiangdu.gov.cn",
    "隆尧县": "https://www.longyao.gov.cn",
    "临西县": "https://www.linxi.gov.cn",
    "宁晋县": "https://www.ningjin.gov.cn",
    "威县": "https://www.weixian.gov.cn",
    "巨鹿县": "https://www.julu.gov.cn",
    "南宫市": "https://www.nangong.gov.cn",
    "新河县": "http://www.xinhe.gov.cn",
}

f = Fetcher(delay=1.0)
for name, base in SITES.items():
    url = f"{base}/search.jsp?pn=1&keywords={dbl('办事指南')}"
    try:
        r = f.get(url, referer=base + "/index.html")
        t = r.text
        if is_challenge(t):
            print(f"{name}\tchallenge")
            continue
        hits = re.findall(r'href="([^"]*(?:content|single|detail)[^"]*)"[^>]*>(.{0,50}?)</a>', t, re.S)
        m = re.search(r"<i[^>]*>\s*\d+\s*</i>\s*/\s*(\d+)", t)
        print(f"{name}\tstatus={r.status_code} chars={len(t)} hits={len(hits)} pages={m.group(1) if m else '?'}")
        for h, tt in hits[:4]:
            print("    ", strip_tags(tt)[:40], "|", h[:70])
    except Exception as e:
        print(f"{name}\tERR {type(e).__name__}: {str(e)[:50]}")
    time.sleep(0.5)