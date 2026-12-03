"""探几个区县的「事项目录 / 权责清单」栏目页，看结构能不能解析。"""
import re

from crawl import Fetcher, is_challenge, strip_tags

TARGETS = {
    "隆尧-基层目录": "https://www.longyao.gov.cn/channel/list/14.html",
    "南和-权责清单": "http://info.nanhe.gov.cn/list/lm_list.jsp?pid=11086",
    "南和-公共服务清单": "http://info.nanhe.gov.cn/channelList/11089.html",
    "临西-权责清单": "https://www.linxi.gov.cn/channel/list/23.html",
    "襄都-信息公开指南": "https://www.xiangdu.gov.cn/channel/list/18.html",
    "巨鹿-权责清单": "https://www.julu.gov.cn/xxgk/list/lm_list.jsp?pid=11088",
}

f = Fetcher(delay=1.0)
for name, url in TARGETS.items():
    try:
        r = f.get(url)
    except Exception as e:
        print(f"### {name} {url}\nERR {type(e).__name__}: {e}\n")
        continue
    html = r.text
    print(f"### {name} {url}")
    print(f"status={r.status_code} chars={len(html)} challenge={is_challenge(html)}")
    rows = re.findall(r"<tr[^>]*>(.*?)</tr>", html, re.S)
    print(f"tr={len(rows)}")
    for tr in rows[:4]:
        cells = [strip_tags(c) for c in re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)]
        print("   ROW:", " | ".join(c[:40] for c in cells[:6]))
    a = re.findall(r"<a[^>]+href=\"([^\"]+)\"[^>]*>(.{0,60}?)</a>", html, re.S)
    print(f"links={len(a)}")
    for h, txt in a[:10]:
        print("   A:", strip_tags(txt)[:40], "|", h[:90])
    print("   pdfs:", html.count(".pdf"))
    print()