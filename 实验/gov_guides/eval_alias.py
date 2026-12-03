"""别名扩展后的金标评测：对比「原句」与「原句+官方词」。"""
import json

from bm25 import BM25

CHUNKS = r"E:\毕业设计\data\processed\chunks.jsonl"
GOLD = r"E:\毕业设计\data\gold\queries.jsonl"
ALIAS = r"E:\毕业设计\data\processed\aliases.json"

docs = [json.loads(l) for l in open(CHUNKS, encoding="utf-8")]
gold = [json.loads(l) for l in open(GOLD, encoding="utf-8")]
aliases = {k: v for k, v in json.load(open(ALIAS, encoding="utf-8")).items() if not k.startswith("_")}
bm = BM25(docs)


def expand(q):
    extra = []
    for k, vs in aliases.items():
        if k in q:
            extra.extend(vs)
    if not extra:
        return q
    return q + " " + " ".join(dict.fromkeys(extra))


def run(q):
    res = bm.score(q)[:5]
    return [docs[i]["item"] for _, i in res], [s for s, _ in res]


def metrics(answerable, use_alias):
    p1 = r5 = mrr = 0.0
    rows = []
    for g in answerable:
        q = expand(g["query"]) if use_alias else g["query"]
        items, scores = run(q)
        hit1 = 1 if items and items[0] in g["expect"] else 0
        hit5 = 1 if any(it in g["expect"] for it in items) else 0
        rr = 0.0
        for rank, it in enumerate(items, 1):
            if it in g["expect"]:
                rr = 1.0 / rank
                break
        p1 += hit1
        r5 += hit5
        mrr += rr
        rows.append((g["qid"], g["query"], items[0] if items else "-", hit1, hit5, rr, scores[0] if scores else 0))
    n = len(answerable)
    return p1 / n, r5 / n, mrr / n, rows


ans = [g for g in gold if g["expect"]]
noans = [g for g in gold if not g["expect"]]

b1, b5, bmrr, _ = metrics(ans, False)
a1, a5, amrr, rows = metrics(ans, True)

print(f"{'指标':8s} {'原句':>8s} {'+别名':>8s}")
print(f"{'P@1':8s} {b1:8.3f} {a1:8.3f}")
print(f"{'Recall@5':8s} {b5:8.3f} {a5:8.3f}")
print(f"{'MRR':8s} {bmrr:8.3f} {amrr:8.3f}")

print("\n变化明细：")
for qid, q, top1, h1, h5, rr, sc in rows:
    print(f"  {qid} {q[:18]:18s} top1={top1[:22]:22s} P@1={h1} R@5={h5}")

print("\n无答案样本（扩展后 Top1 分数）：")
for g in noans:
    q = expand(g["query"])
    items, scores = run(q)
    print(f"  {g['qid']} {g['query'][:14]:14s} score={scores[0]:6.2f} 最像={items[0][:20]}")