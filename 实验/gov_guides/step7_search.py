"""试南和站内搜索：能不能枚举出「办事指南」类文章。"""
import re

from crawl import Fetcher, is_challenge, strip_tags

BASE = "http://info.nanhe.gov.cn"
f = Fetcher(delay=1.0)

tries = [
    ("GET", f"{BASE}/search.jsp?title=%E5%8A%9E%E4%BA%8B%E6%8C%87%E5%8D%97", None),
    ("GET", f"{BASE}/search.jsp?searchword=%E5%8A%9E%E4%BA%8B%E6%8C%87%E5%8D%97", None),
    ("GET", f"{BASE}/search.jsp?key=%E5%8A%9E%E4%BA%8B%E6%8C%87%E5%8D%97", None),
    ("POST", f"{BASE}/search.jsp", {"title": "办事指南", "content": "", "referenceNumber": "", "timefrom": "", "timeto": "", "state": ""}),
]

for method, url, data in tries:
    try:
        if method == "GET":
            r = f.get(url, referer=BASE + "/index.html")
        else:
            r = f.post(url, data, referer=BASE + "/index.html")
        html = r.text
        print(f"--- {method} {url[-60:]} status={r.status_code} chars={len(html)} challenge={is_challenge(html)}")
        hits = re.findall(r'href="(/content/[^"]+)"[^>]*>(.{0,60}?)</a>', html, re.S)
        print("   content links:", len(hits))
        for h, t in hits[:12]:
            print("     ", strip_tags(t)[:50], "|", h)
        if "没有" in html or "无结果" in html:
            print("   (页面提示无结果)")
    except Exception as e:
        print(f"--- {method} {url[-40:]} ERR {type(e).__name__}: {e}")