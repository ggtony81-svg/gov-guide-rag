"""混合召回评测：BM25 / 向量 / RRF 融合，再统一重排。"""
import json
import os
import time

import numpy as np

from bm25 import BM25
from rerank import rerank_scores
from vec import model

CHUNKS = r"E:\毕业设计\data\processed\chunks.jsonl"
GOLD = r"E:\毕业设计\data\gold\queries.jsonl"
ALIAS = r"E:\毕业设计\data\processed\aliases.json"
VEC = r"E:\毕业设计\data\index\chunk_vectors.npy"

docs = [json.loads(l) for l in open(CHUNKS, encoding="utf-8")]
gold = [json.loads(l) for l in open(GOLD, encoding="utf-8")]
aliases = {k: v for k, v in json.load(open(ALIAS, encoding="utf-8")).items() if not k.startswith("_")}
vecs = np.load(VEC)
bm = BM25(docs)
ANS = [g for g in gold if g["expect"]]


def expand(q):
    extra = [v for k, vs in aliases.items() if k in q for v in vs]
    return q + (" " + " ".join(dict.fromkeys(extra)) if extra else "")


def bm25_idx(q, k=10):
    return [i for _, i in bm.score(expand(q), name_weight=0.8)[:k]]


_qcache = {}


def vec_idx(q, k=10):
    if q not in _qcache:
        _qcache[q] = model().encode([q], normalize_embeddings=True)[0]
    sims = vecs @ _qcache[q]
    return list(np.argsort(-sims)[:k])


def hybrid(q, k=15):
    """RRF 融合两路召回。"""
    pool = {}
    for name, idx in (("bm", bm25_idx(q, 10)), ("vec", vec_idx(q, 10))):
        for rank, i in enumerate(idx):
            pool[i] = pool.get(i, 0.0) + 1.0 / (60 + rank + 1)
    order = sorted(pool, key=lambda i: -pool[i])[:k]
    return order


def recall_at(strategy, k):
    hit = 0
    for g in ANS:
        if strategy == "bm":
            idx = bm25_idx(g["query"], k)
        elif strategy == "vec":
            idx = vec_idx(g["query"], k)
        else:
            idx = hybrid(g["query"], k)
        if any(docs[i]["item"] in g["expect"] for i in idx):
            hit += 1
    return hit / len(ANS)


print("候选池召回率（正确事项是否进池）：")
for name, s, k in (("BM25@10", "bm", 10), ("向量@10", "vec", 10), ("融合@15", "hyb", 15)):
    t0 = time.time()
    print(f"  {name:10s} {recall_at(s, k):.3f}  ({time.time()-t0:.0f}s)")

print("\nq30 专项检查：")
q30 = next(g for g in gold if g["qid"] == "q30")
for name, idx in (("BM25", bm25_idx(q30["query"], 10)), ("向量", vec_idx(q30["query"], 10))):
    print(f"  {name} top3: {[docs[i]['item'][:16] for i in idx[:3]]}")

print("\n融合 + 重排（52 条可答）：")
t0 = time.time()
p1 = r5 = mrr = 0.0
cache = {}
for g in ANS:
    idx = hybrid(g["query"], 15)
    sc = rerank_scores(expand(g["query"]), [docs[i]["text"] for i in idx])
    order = sorted(range(len(idx)), key=lambda x: -sc[x])
    items = [docs[idx[x]]["item"] for x in order[:5]]
    hit1 = 1 if items[0] in g["expect"] else 0
    hit5 = 1 if any(it in g["expect"] for it in items) else 0
    rr = next((1.0 / (r + 1) for r, it in enumerate(items) if it in g["expect"]), 0.0)
    p1 += hit1
    r5 += hit5
    mrr += rr
    cache[g["qid"]] = {"top1": items[0], "top5": items, "score": sc[order[0]], "hit1": hit1}
    if not hit1:
        print(f"  错: {g['qid']} {g['query'][:18]:18s} -> {items[0][:26]}")
n = len(ANS)
print(f"  P@1={p1/n:.3f}  R@5={r5/n:.3f}  MRR={mrr/n:.3f}  ({time.time()-t0:.0f}s)")
json.dump(cache, open(r"E:\毕业设计\data\gold\hybrid_cache.json", "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)