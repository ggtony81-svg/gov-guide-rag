"""看一篇办事指南文章的结构：正文、附件、字段。"""
import re
import time

from crawl import Fetcher, is_challenge, strip_tags

f = Fetcher(delay=1.2)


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


for u in ("http://info.nanhe.gov.cn/content/11049/64473.html",
          "http://info.nanhe.gov.cn/content/11049/64482.html"):
    r = get_ok(u)
    print("###", u, "->", "FAIL" if r is None else f"chars={len(r.text)}")
    if not r:
        continue
    t = r.text
    atts = re.findall(r'href="([^"]+\.(?:pdf|doc|docx|xls|xlsx|zip))"', t)
    print("  attachments:", atts)
    body = re.sub(r"<script.*?</script>", "", t, flags=re.S)
    body = re.sub(r"<style.*?</style>", "", body, flags=re.S)
    text = strip_tags(body)
    text = re.sub(r"\s+", " ", text)
    i = text.find("字号")
    print("  text len:", len(text))
    print("  body:", text[:1400])
    print()