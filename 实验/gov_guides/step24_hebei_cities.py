"""河北其他地市：政务服务入口是不是也全指向 hbzwfw。"""
import re

from crawl import Fetcher, is_challenge, strip_tags

SITES = {
    "石家庄": "http://www.sjz.gov.cn",
    "唐山": "http://www.tangshan.gov.cn",
    "保定": "http://www.bd.gov.cn",
    "邯郸": "http://www.hd.gov.cn",
    "廊坊": "http://www.lf.gov.cn",
    "沧州": "http://www.cangzhou.gov.cn",
}

f = Fetcher(delay=1.0)
for name, base in SITES.items():
    try:
        r = f.get(base + "/")
        t = r.text
        flag = "challenge" if is_challenge(t) else f"{r.status_code}/{len(t)}"
        zw = sorted({h for h in re.findall(r'https?://[a-z0-9.\-]*hbzwfw\.gov\.cn[^"\']*', t)})
        local = [
            (strip_tags(x)[:16], h)
            for h, x in re.findall(r'<a[^>]+href="([^"]+)"[^>]*>(.{0,30}?)</a>', t, re.S)
            if "办事" in strip_tags(x) or "政务" in strip_tags(x)
        ][:4]
        print(f"{name}\t{flag}\thbzwfw链接={len(zw)}")
        for txt, h in local:
            print(f"    {txt} | {h[:80]}")
    except Exception as e:
        print(f"{name}\tERR {type(e).__name__}: {str(e)[:50]}")