"""从邢台市政府首页提取区县站点链接。"""
import re
import requests

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124.0 Safari/537.36"}
r = requests.get("http://www.xingtai.gov.cn/", headers=UA, timeout=20)
r.encoding = "utf-8"
t = r.text

links = re.findall(r'<a[^>]+href="(https?://[^"]*?(?:nanhe|renze|xiangdu|xindu|shahe|nangong|lincheng|neiqiu|baixiang|longyao|ningjin|julu|pingxiang|xinhe|guangzong|weixian|qinghe|linxi)[^"]*)"[^>]*>([^<]{0,30})', t)
seen = {}
for u, name in links:
    host = re.sub(r"^https?://", "", u).split("/")[0]
    seen.setdefault(host, name.strip())
for h, n in seen.items():
    print(h, "|", n)
print("total hosts", len(seen))

print("--- 所有 .gov.cn 域名 ---")
hosts = sorted({re.sub(r"^https?://", "", h).split("/")[0] for h in re.findall(r'https?://([a-z0-9.\-]+\.gov\.cn)', t)})
print(hosts)