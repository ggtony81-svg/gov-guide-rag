"""用解析器测 3 个事项，看抽出来的结构对不对。"""
import json

import requests

from js_parse import parse

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124.0 Safari/537.36"}
s = requests.Session()
s.headers.update(UA)

rows = [json.loads(l) for l in open(r"E:\毕业设计\data\gov_guides\jiangsu_suzhou.jsonl", encoding="utf-8")]
names = ("失业保险金申领", "购买自住住房提取住房公积金", "户口迁移")
for nm in names:
    it = next((r for r in rows if nm in (r["task_name"] or "")), None)
    if not it:
        print("skip", nm)
        continue
    url = f"https://www.jszwfw.gov.cn/jszwfw/bscx/itemlist/bszn.do?webId=3&iddept_ql_inf={it['task_code']}&ql_kind=07"
    r = s.get(url, timeout=25)
    r.encoding = r.apparent_encoding or "utf-8"
    d = parse(r.text, it["task_code"])
    d.pop("_text", None)
    print("=====", it["task_name"])
    for k, v in d.items():
        if isinstance(v, list):
            print(f"  {k}: {len(v)} 项 {v[:2]}")
        else:
            print(f"  {k}: {str(v)[:70]}")