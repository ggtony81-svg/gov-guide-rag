"""看站内搜索的实现：search() 调哪个接口。"""
import re
import time

import requests

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124.0 Safari/537.36"}

for js in ("/main/template/js/util.js", "/main/template/js/info.js"):
    url = "http://info.nanhe.gov.cn" + js
    r = requests.get(url, headers=UA, timeout=20)
    r.encoding = "gb18030"
    t = r.text
    print(f"=== {js} chars={len(t)}")
    for m in re.finditer(r"function\s+(\w+)\s*\(", t):
        print("  fn:", m.group(1))
    for m in re.finditer(r"(search\.jsp[^\"']*|\.do\?[^\"']*|ajax\([^)]{0,120})", t):
        print("  call:", m.group(0)[:150].replace("\n", " "))
    if "search" in t:
        i = t.find("search")
        print("  ctx:", t[max(0, i - 200): i + 300].replace("\n", " "))