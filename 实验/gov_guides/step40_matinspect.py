"""看一个材料字段没抽到的页面，材料区块长什么样。"""
import json
import re

import requests

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124.0 Safari/537.36"}
s = requests.Session()
s.headers.update(UA)

recs = [json.loads(l) for l in open(r"E:\毕业设计\data\gov_guides\jiangsu_suzhou\guides.jsonl", encoding="utf-8")]
bad = [r for r in recs if not r.get("申请材料")][:2]
for r in bad:
    print("###", r["事项名称"][:30], "|", r.get("实施主体"))
    rr = s.get(r["url"], timeout=25)
    rr.encoding = rr.apparent_encoding or "utf-8"
    t = re.sub(r"<script.*?</script>", " ", rr.text, flags=re.S)
    t = re.sub(r"<[^>]+>", " ", t)
    t = re.sub(r"\s+", " ", t.replace("&nbsp;", " "))
    i = t.find("材料名称")
    print("  材料名称 idx:", i)
    if i > 0:
        print("  ", t[i - 60:i + 300])