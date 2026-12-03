"""看南和公告公示列表页的结构：条目、分页、附件链接。"""
import re
import time
import requests

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124.0 Safari/537.36"}
URL = "http://info.nanhe.gov.cn/channelList/11049.html"

for i in range(4):
    r = requests.get(URL, headers=UA, timeout=20)
    r.encoding = "gb18030"
    t = r.text
    print(f"try{i} status={r.status_code} bytes={len(r.content)} chars={len(t)} "
          f"content_links={len(re.findall(r'/content/[0-9]+/[0-9]+\.html', t))} "
          f"file_links={t.count('/main/file/')} guide={t.count('办事指南')}")
    time.sleep(1)
    if len(t) > 5000:
        break

print("--- 前 20 个 content 链接 ---")
for h, title in re.findall(r'<a href="(/content/[^"]+)"[^>]*?>(.{0,60})', t)[:20]:
    print(" ", h, "|", re.sub(r"<[^>]+>", "", title).strip())

print("--- 分页相关 ---")
for pat in [r"totalPage\s*[:=]\s*\d+", r"pageCount\s*[:=]\s*\d+", r"\?pn=\d+", r"_2\.html", r"createPageHTML[^;]{0,80}"]:
    print(" ", pat, re.findall(pat, t)[:6])
print("--- last 800 chars ---")
print(t[-800:])