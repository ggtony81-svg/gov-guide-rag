"""政务服务检索管道：别名扩展 → BM25+向量融合召回 → 重排。

用法：
    from pipeline import GuidePipeline
    p = GuidePipeline()
    res = p.search("失业了能领多久失业金", top_k=5)
    ans = p.answer("护照怎么办")          # 含拒答判断
"""
import json
import os
from dataclasses import dataclass

import numpy as np

from bm25 import BM25
from rerank import rerank_scores
from vec import model as vec_model

BASE = r"E:\毕业设计"
CHUNKS = os.path.join(BASE, r"data\processed\chunks.jsonl")
ALIAS = os.path.join(BASE, r"data\processed\aliases.json")
VEC = os.path.join(BASE, r"data\index\chunk_vectors.npy")


@dataclass
class Chunk:
    item: str
    section: str
    text: str
    url: str = ""
    dept: str = ""


@dataclass
class Candidate:
    chunk: Chunk
    rerank_score: float = 0.0
    rrf: float = 0.0
    bm25: float = 0.0
    vec: float = 0.0


class GuidePipeline:
    """一次加载，反复查询。"""

    def __init__(self, use_rerank=True, pool_size=15, rrf_k=60):
        self.use_rerank = use_rerank
        self.pool_size = pool_size
        self.rrf_k = rrf_k

        raw = [json.loads(l) for l in open(CHUNKS, encoding="utf-8")]
        self.chunks = [Chunk(item=d["item"], section=d.get("section", ""),
                             text=d["text"], url=d.get("url", ""),
                             dept=d.get("dept", "")) for d in raw]
        self.vectors = np.load(VEC)
        self.bm25 = BM25(raw)
        self.aliases = {k: v for k, v in
                        json.load(open(ALIAS, encoding="utf-8")).items()
                        if not k.startswith("_")}
        self._qvec = {}

    # ---------- 查询处理 ----------

    def expand(self, query):
        extra = [v for k, vs in self.aliases.items() if k in query for v in vs]
        return query + (" " + " ".join(dict.fromkeys(extra)) if extra else "")

    def _query_vector(self, query):
        if query not in self._qvec:
            self._qvec[query] = vec_model().encode([query], normalize_embeddings=True)[0]
        return self._qvec[query]

    # ---------- 两路召回 ----------

    def recall_bm25(self, query, k=10):
        q = self.expand(query)
        return [(i, s) for s, i in self.bm25.score(q, name_weight=0.8)[:k]]

    def recall_vector(self, query, k=10):
        sims = self.vectors @ self._query_vector(query)
        idx = np.argsort(-sims)[:k]
        return [(int(i), float(sims[i])) for i in idx]

    # ---------- 融合 + 重排 ----------

    def fuse(self, query):
        pool = {}
        for tagged, offset in ((self.recall_bm25(query), "bm25"),
                               (self.recall_vector(query), "vec")):
            for rank, (idx, s) in enumerate(tagged):
                c = pool.setdefault(idx, Candidate(chunk=self.chunks[idx]))
                c.rrf += 1.0 / (self.rrf_k + rank + 1)
                setattr(c, offset, s)
        return sorted(pool.values(), key=lambda c: -c.rrf)[:self.pool_size]

    def search(self, query, top_k=5):
        cands = self.fuse(query)
        if self.use_rerank and cands:
            q = self.expand(query)
            scores = rerank_scores(q, [c.chunk.text for c in cands])
            for c, s in zip(cands, scores):
                c.rerank_score = s
            cands = sorted(cands, key=lambda c: -c.rerank_score)
        return cands[:top_k]

    # ---------- 对外答案 ----------

    def answer(self, query, top_k=5):
        cands = self.search(query, top_k)
        best = cands[0] if cands else None
        return {
            "query": query,
            "items": _unique_items(cands),
            "top1": best.chunk.item if best else None,
            "score": best.rerank_score if best else 0.0,
            "candidates": cands,
        }


def _unique_items(cands):
    out = []
    for c in cands:
        if c.chunk.item not in out:
            out.append(c.chunk.item)
    return out


if __name__ == "__main__":
    import sys
    import time

    p = GuidePipeline()
    print(f"已加载 {len(p.chunks)} 块 / {len(p.vectors)} 向量 / {len(p.aliases)} 条别名")
    for q in (sys.argv[1:] or ["失业了能领多久失业金", "医保卡里的钱能取出来吗", "护照怎么办"]):
        t0 = time.time()
        r = p.answer(q)
        print(f"\nQ: {q}   ({time.time()-t0:.1f}s)")
        print(f"   Top1: {r['top1']}  score={r['score']:.3f}")
        print(f"   候选事项: {r['items'][:3]}")