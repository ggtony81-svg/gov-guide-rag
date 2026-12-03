"""重排评测：BM25 召回 top10 → CrossEncoder 重排 → 取 top5。"""
import json
import time

from bm25 import BM25
from rerank import rerank_scores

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
    return q + (" " + " ".join(dict.fromkeys(extra)) if extra else "")


def recall(q, k=10):
    return [docs[i] for _, i in bm.score(expand(q))[:k]]


t0 = time.time()
p1 = r5 = mrr = 0.0
ans = [g for g in gold if g["expect"]]
noans = [g for g in gold if not g["expect"]]
rows = []
for g in ans:
    cands = recall(g["query"])
    scores = rerank_scores(expand(g["query"]), [c["text"] for c in cands])
    order = sorted(range(len(cands)), key=lambda i: -scores[i])[:5]
    items = [cands[i]["item"] for i in order]
    hit1 = 1 if items and items[0] in g["expect"] else 0
    hit5 = 1 if any(it in g["expect"] for it in items) else 0
    rr = next((1.0 / (r + 1) for r, it in enumerate(items) if it in g["expect"]), 0.0)
    p1 += hit1
    r5 += hit5
    mrr += rr
    rows.append((g["qid"], g["query"], items[0] if items else "-", scores[order[0]] if order else 0, hit1, hit5))

n = len(ans)
print(f"重排后：P@1={p1/n:.3f}  R@5={r5/n:.3f}  MRR={mrr/n:.3f}  （耗时 {time.time()-t0:.0f}s）\n")
for qid, q, top1, sc, h1, h5 in rows:
    print(f"  {qid} {q[:18]:18s} top1={top1[:26]:26s} {sc:.2f} P@1={h1} R@5={h5}")

print("\n无答案样本的重排最高分：")
ns = []
for g in noans:
    cands = recall(g["query"])
    scores = rerank_scores(expand(g["query"]), [c["text"] for c in cands])
    top = max(scores)
    ns.append(top)
    print(f"  {g['qid']} {g['query'][:14]:14s} 最高分={top:.3f}")

print("\n拒答阈值（可答样本的最低分 vs 无答案样本的最高分）：")
print(f"  可答 top1 分数范围：{min(r[3] for r in rows):.3f} ~ {max(r[3] for r in rows):.3f}")
print(f"  无答案 最高分范围：{min(ns):.3f} ~ {max(ns):.3f}")