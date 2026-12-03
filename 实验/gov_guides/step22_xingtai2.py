"""邢台市本级：带重试绕过校验页，再看有没有办事指南栏目。"""
import re
import time

from crawl import Fetcher, is_challenge, strip_tags

f = Fetcher(delay=1.5)
BASE = "http://www.xingtai.gov.cn"


def get_ok(url, tries=5):
    for i in range(tries):
        try:
            r = f.get(url, referer=BASE + "/")
            if not is_challenge(r.text):
                return r
            print(f"  challenge#{i}, retry")
        except Exception as e:
            print("  err", type(e).__name__)
        time.sleep(3)
    return None


r = get_ok(BASE + "/")
if r is None:
    print("市本级首页：5 次都被校验页拦住")
else:
    t = r.text
    print("OK chars", len(t))
    KEY = re.compile(r"办事|指南|事项|审批|服务")
    seen = set()
    for m in re.finditer(r'<a[^>]+href="([^"]+)"[^>]*>(.{0,40}?)</a>', t, re.S):
        href, txt = m.group(1), strip_tags(m.group(2))
        if txt and KEY.search(txt) and href not in seen and not href.startswith("javascript"):
            seen.add(href)
            u = href if href.startswith("http") else BASE + ("" if href.startswith("/") else "/") + href
            print(f"  {txt[:24]:24s} {u[:85]}")