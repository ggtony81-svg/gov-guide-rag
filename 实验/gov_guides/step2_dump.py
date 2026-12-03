"""把南和列表页存下来，单独看分页和条目结构。"""
import re
import requests

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124.0 Safari/537.36"}
URL = "http://info.nanhe.gov.cn/channelList/11049.html"

r = requests.get(URL, headers=UA, timeout=20)
r.encoding = "gb18030"
t = r.text
open("list_11049.html", "w", encoding="utf-8").write(t)

# 分页线索
idx = t.rfind("page")
tail = t[-2000:]
print("TAIL>>", tail.replace("\n", " ")[:1200])

# 找包含“页”或“共”的片段
for m in re.finditer(r"(共\s*\d+\s*页|共\s*\d+\s*条|totalPage|pageNum|pn\s*=)", t):
    print("HIT:", t[max(0, m.start() - 100): m.start() + 120].replace("\n", " "))

# 条目：li 结构
lis = re.findall(r"<li>(.*?)</li>", t, re.S)
print("li count", len(lis))
for li in lis[:3]:
    print("LI>>", re.sub(r"\s+", " ", li)[:200])