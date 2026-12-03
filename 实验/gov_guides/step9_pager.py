"""找列表页的分页实现 + 看襄都权责清单页。"""
import re
import time

from crawl import Fetcher, is_challenge, strip_tags

f = Fetcher(delay=1.2)


def get_ok(url, tries=4):
    for _ in range(tries):
        try:
            r = f.get(url)
            if not is_challenge(r.text):
                return r
        except Exception:
            pass
        time.sleep(2)
    return None


r = get_ok("http://info.nanhe.gov.cn/channelList/11049.html")
if r:
    t = r.text
    open("nanhe_11049.html", "w", encoding="utf-8").write(t)
    print("saved", len(t))
    for kw in ("下一页", "上一页", "共", "页", "pageNo", "pageNum", "pn", "createPage"):
        for m in list(re.finditer(kw, t))[:3]:
            seg = t[max(0, m.start() - 90): m.start() + 90].replace("\n", " ")
            print(f"[{kw}]", seg[:190])
    print("--- scripts ---")
    for s in re.findall(r"<script[^>]*src=\"([^\"]+)\"", t):
        print("  ", s)

print("\n=== 襄都 权责清单 237")
r = get_ok("https://www.xiangdu.gov.cn/channel/list/237.html")
if r:
    t = r.text
    print("chars", len(t))
    rows = re.findall(r"<tr[^>]*>(.*?)</tr>", t, re.S)
    print("tr", len(rows))
    for tr in rows[:6]:
        cells = [strip_tags(c) for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", tr, re.S)]
        print("  ROW:", " | ".join(c[:30] for c in cells[:5]))
    for h, txt in re.findall(r'<a[^>]+href="([^"]+)"[^>]*>(.{0,40}?)</a>', t, re.S)[:15]:
        print("  A:", strip_tags(txt)[:30], "|", h[:70])