"""验证：南和文章页有没有 PDF 附件、列表页分页能不能走、襄都部门页长啥样。"""
import re
import time

from crawl import Fetcher, is_challenge, strip_tags

f = Fetcher(delay=1.2)


def try_get(url, tries=3, **kw):
    for i in range(tries):
        try:
            r = f.get(url, **kw)
            if is_challenge(r.text):
                print(f"    (challenge on try{i})")
                time.sleep(2)
                continue
            return r
        except Exception as e:
            print(f"    (err try{i}: {type(e).__name__})")
            time.sleep(2)
    return None


print("=== 文章页 /content/11049/71658.html")
r = try_get("http://info.nanhe.gov.cn/content/11049/71658.html")
if r:
    t = r.text
    print(f"status={r.status_code} chars={len(t)} challenge={is_challenge(t)}")
    for m in re.findall(r'href="([^"]+\.(?:pdf|doc|docx|xls|xlsx))"', t):
        print("  附件:", m)
    body = strip_tags(re.sub(r"<script.*?</script>", "", t, flags=re.S))
    print("  正文片段:", re.sub(r"\s+", " ", body)[:300])

print("\n=== 列表分页 ?pn=2 / ?pn=5")
for pn in (2, 5):
    r = try_get(f"http://info.nanhe.gov.cn/channelList/11049.html?pn={pn}")
    if r:
        t = r.text
        hits = re.findall(r'href="(/content/[^"]+)"[^>]*>(.{0,50}?)</a>', t, re.S)
        print(f"  pn={pn} chars={len(t)} links={len(hits)} first={strip_tags(hits[0][1])[:40] if hits else '-'}")

print("\n=== 襄都 18.html 全部部门链接")
r = try_get("https://www.xiangdu.gov.cn/channel/list/18.html")
if r:
    t = r.text
    seen = set()
    for h, txt in re.findall(r'<a[^>]+href="([^"]+)"[^>]*>(.{0,40}?)</a>', t, re.S):
        txt = strip_tags(txt)
        if txt and h not in seen and ("list" in h or "channel" in h):
            seen.add(h)
            print("  ", txt[:24], "|", h[:80])