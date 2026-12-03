"""融合召回下的拒答分数（12 条无答案）。"""
import json

import numpy as np

from bm25 import BM25
from eval_hybrid import bm25_idx, expand, hybrid, vec_idx, docs, gold
from rerank import rerank_scores

ANS = [g for g in gold if not g["expect"]]
scores = []
for g in ANS:
    idx = hybrid(g["query"], 15)
    sc = rerank_scores(expand(g["query"]), [docs[i]["text"] for i in idx])
    best = max(sc)
    scores.append((g["qid"], g["query"], best, docs[idx[int(np.argmax(sc))]]["item"]))
    print(f"  {g['qid']} {g['query'][:18]:18s} {best:5.2f}  {docs[idx[int(np.argmax(sc))]]['item'][:24]}")

ans_cache = json.load(open(r"E:\毕业设计\data\gold\hybrid_cache.json", encoding="utf-8"))
amin = min(v["score"] for v in ans_cache.values())
print(f"\n可答最低分 {amin:.3f}，无答案最高分 {max(s[2] for s in scores):.3f}")
for tau in (0.5, 0.6, 0.7, 0.8):
    ok = sum(1 for s in scores if s[2] < tau)
    bad = sum(1 for v in ans_cache.values() if v["score"] < tau)
    print(f"  τ={tau}: 正确拒 {ok}/12, 误拒 {bad}/52")