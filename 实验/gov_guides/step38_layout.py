"""看详情页真实排布：打印标签附近的文本。"""
import json
import re

import requests

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124.0 Safari/537.36"}
s = requests.Session()
s.headers.update(UA)

rows = [json.loads(l) for l in open(r"E:\毕业设计\data\gov_guides\jiangsu_suzhou.jsonl", encoding="utf-8")]
it = next(r for r in rows if "失业保险金申领" in (r["task_name"] or ""))
url = (f"https://www.jszwfw.gov.cn/jszwfw/bscx/itemlist/bszn.do?webId=3"
       f"&iddept_ql_inf={it['task_code']}&ql_kind=07")
r = s.get(url, timeout=25)
print("status", r.status_code, len(r.content))
r.encoding = r.apparent_encoding or "utf-8"
t = r.text
txt = re.sub(r"<script.*?</script>", " ", t, flags=re.S)
txt = re.sub(r"<style.*?</style>", " ", txt, flags=re.S)
txt = re.sub(r"<[^>]+>", " ", txt)
txt = re.sub(r"\s+", " ", txt.replace("&nbsp;", " "))
print("text len", len(txt))
for kw in ("受理条件", "申请材料", "办理材料", "承诺", "咨询", "电话", "办理地点", "办理时间"):
    i = txt.find(kw)
    print(f"[{kw}] idx={i}")
i = txt.find("受理条件")
if i > 0:
    print("\n=== 受理条件附近 ===")
    print(txt[i:i + 900])