"""用真实搜索接口 /search.jsp?pn=1&keywords=（双重编码）找办事指南文章。"""
import re
import time
from urllib.parse import quote

from crawl import Fetcher, is_challenge, strip_tags

f = Fetcher(delay=1.2)


def dbl(s):
    return quote(quote(s, safe=""), safe="")


def get_ok(url, tries=4):
    for _ in range(tries):
        try:
            r = f.get(url, referer="http://info.nanhe.gov.cn/index.html")
            if not is_challenge(r.text):
                return r
        except Exception:
            pass
        time.sleep(2)
    return None


for kw in ("办事指南", "进驻事项", "一件事一次办"):
    url = f"http://info.nanhe.gov.cn/search.jsp?pn=1&keywords={dbl(kw)}"
    r = get_ok(url)
    print("###", kw, "->", "FAIL" if r is None else f"chars={len(r.text)}")
    if not r:
        continue
    t = r.text
    hits = re.findall(r'href="(/content/[^"]+)"[^>]*title="([^"]*)"', t)
    if not hits:
        hits = [(h, strip_tags(x)) for h, x in re.findall(r'href="(/content/[^"]+)"[^>]*>(.{0,80}?)</a>', t, re.S)]
    print("  hits:", len(hits))
    for h, tt in hits[:15]:
        print("   ", tt[:60], "|", h)
    m = re.search(r'<i[^>]*>\s*1\s*</i>\s*/\s*(\d+)', t)
    print("  pages:", m.group(1) if m else "?", "| 共N条:", re.findall(r"共\s*(\d+)\s*条", t)[:3])