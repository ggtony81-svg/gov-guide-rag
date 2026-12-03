"""扫各区县站点首页，找出「办事 / 服务指南 / 政务公开」类栏目链接。"""
import json
import re
import sys

from crawl import Fetcher, abs_url, is_challenge, strip_tags

SITES = {
    "襄都区": "https://www.xiangdu.gov.cn/",
    "信都区": "https://www.xindu.gov.cn/",
    "任泽区": "http://www.renze.gov.cn/",
    "南和区": "http://info.nanhe.gov.cn/",
    "南宫市": "https://www.nangong.gov.cn/",
    "临城县": "https://www.lincheng.gov.cn/",
    "隆尧县": "https://www.longyao.gov.cn/",
    "宁晋县": "https://www.ningjin.gov.cn/",
    "巨鹿县": "https://www.julu.gov.cn/",
    "平乡县": "http://www.pingxiang.gov.cn/",
    "新河县": "http://www.xinhe.gov.cn/",
    "威县": "https://www.weixian.gov.cn/",
    "临西县": "https://www.linxi.gov.cn/",
}

KEY = re.compile(r"办事|服务指南|政务服务|权责清单|公共服务|事项|指南|审批")


def scan(name, url):
    f = Fetcher(delay=0.8)
    try:
        r = f.get(url)
    except Exception as e:
        return {"name": name, "url": url, "error": f"{type(e).__name__}: {e}"}
    html = r.text
    if is_challenge(html):
        return {"name": name, "url": url, "error": "challenge page"}
    links = []
    for m in re.finditer(r"<a[^>]+href=\"([^\"]+)\"[^>]*>(.{0,40}?)</a>", html, re.S):
        href, txt = m.group(1), strip_tags(m.group(2))
        if not txt or href.startswith(("javascript", "#", "mailto")):
            continue
        if KEY.search(txt):
            links.append((txt, abs_url(url, href)))
    # 去重
    seen, out = set(), []
    for txt, u in links:
        if u in seen:
            continue
        seen.add(u)
        out.append((txt, u))
    return {"name": name, "url": url, "status": r.status_code, "links": out[:40]}


if __name__ == "__main__":
    res = []
    for n, u in SITES.items():
        d = scan(n, u)
        res.append(d)
        print(f"=== {n} {u} -> {d.get('error') or f'{len(d['links'])} links'}")
        for txt, u2 in d.get("links", []):
            print("   ", txt, "|", u2)
    json.dump(res, open("nav_links.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)