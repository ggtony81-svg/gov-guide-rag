"""深度审计：金标泄露率、召回天花板、抽样核对线上页面。"""
import json

import requests

from bm25 import BM25

CHUNKS = r"E:\毕业设计\data\processed\chunks.jsonl"
GOLD = r"E:\毕业设计\data\gold\queries.jsonl"
ALIAS = r"E:\毕业设计\data\processed\aliases.json"
GUIDES = r"E:\毕业设计\data\gov_guides\jiangsu_suzhou\guides.jsonl"

docs = [json.loads(l) for l in open(CHUNKS, encoding="utf-8")]
gold = [json.loads(l) for l in open(GOLD, encoding="utf-8")]
aliases = {k: v for k, v in json.load(open(ALIAS, encoding="utf-8")).items() if not k.startswith("_")}
guides = [json.loads(l) for l in open(GUIDES, encoding="utf-8")]
bm = BM25(docs)


def expand(q):
    extra = [v for k, vs in aliases.items() if k in q for v in vs]
    return q + (" " + " ".join(dict.fromkeys(extra)) if extra else "")


ans = [g for g in gold if g["expect"]]

print("=" * 60)
print("F. 金标泄露率（问题里直接含官方事项名）")
print("=" * 60)
leak = [g["qid"] for g in ans if any(e in g["query"] for e in g["expect"])]
print(f"直接含事项名: {len(leak)}/{len(ans)}  {leak}")
print("（含事项名的问题，检索几乎必中，会抬高均值）")

print("\n" + "=" * 60)
print("G. 召回天花板（BM25 top10 是否装得下正确事项）")
print("=" * 60)
miss = []
for g in ans:
    top10 = [docs[i]["item"] for _, i in bm.score(expand(g["query"]))[:10]]
    if not any(it in g["expect"] for it in top10):
        miss.append(g["qid"])
print(f"Top10 里没有正确事项的: {len(miss)} {miss}")

print("\n" + "=" * 60)
print("H. top5 里的事项是否重复（chunk 级指标虚高）")
print("=" * 60)
dup = 0
for g in ans:
    top5 = [docs[i]["item"] for _, i in bm.score(expand(g["query"]))[:5]]
    if len(set(top5)) < len(top5):
        dup += 1
print(f"top5 出现同事项多块的问题: {dup}/{len(ans)}")

print("\n" + "=" * 60)
print("I. 抽样核对线上页面（3 条）")
print("=" * 60)
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124.0 Safari/537.36"}
s = requests.Session()
s.headers.update(UA)
for g in (guides[3], guides[26], guides[49]):
    try:
        r = s.get(g["url"], timeout=25)
        r.encoding = r.apparent_encoding or "utf-8"
        txt = r.text
        ok_names = g["事项名称"][:8] in txt
        cond = (g.get("受理条件") or "")[:18]
        ok_cond = cond in txt if cond else None
        print(f"  {g['事项名称'][:22]:22s} 页内有名={ok_names} 条件原文可对上={ok_cond}")
    except Exception as e:
        print(f"  {g['事项名称'][:22]:22s} ERR {type(e).__name__}")