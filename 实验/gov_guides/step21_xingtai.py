"""对比基准：邢台市本级网站有没有成规模的办事指南。"""
import re

from crawl import Fetcher, is_challenge, strip_tags

f = Fetcher(delay=1.0)
BASE = "http://www.xingtai.gov.cn"
r = f.get(BASE + "/")
t = r.text
print("status", r.status_code, "chars", len(t), "challenge", is_challenge(t))

KEY = re.compile(r"办事|服务|指南|事项|审批")
seen = set()
for m in re.finditer(r'<a[^>]+href="([^"]+)"[^>]*>(.{0,40}?)</a>', t, re.S):
    href, txt = m.group(1), strip_tags(m.group(2))
    if txt and KEY.search(txt) and href not in seen and not href.startswith("javascript"):
        seen.add(href)
        u = href if href.startswith("http") else BASE + ("" if href.startswith("/") else "/") + href
        print(f"  {txt[:22]:22s} {u[:80]}")

print("--- pdf 链接数 ---", len(re.findall(r"\.pdf", t)))