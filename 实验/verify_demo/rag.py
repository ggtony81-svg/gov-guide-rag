"""检索链路：别名扩展 → BM25 + bge 向量两路召回（合并去重） → CrossEncoder 重排。

四个环节都在任务书技术栈之内：BM25、bge 向量、CrossEncoder、大模型 API。
两路结果直接取并集，不做任何融合加权——候选池只有十几条，最终排序由重排统一决定。
"""
import json
from dataclasses import dataclass

import numpy as np

import common
from bm25 import BM25, tok
from rerank import rerank_scores
from vec import model as vec_model


@dataclass
class Cand:
    idx: int
    item: str
    kind: str
    text: str
    url: str = ""
    dept: str = ""
    bm25: float = 0.0
    vec: float = 0.0
    rerank: float = 0.0

    @property
    def key(self):
        return (self.item, self.kind)


class Retriever:
    """一次加载，反复查询。"""

    def __init__(self, pool_size=15):
        self.docs = common.load_jsonl(common.CHUNKS)
        self.vectors = np.load(common.VEC)
        self.bm25 = BM25(self.docs)
        self.aliases = {k: v for k, v in
                        json.load(open(common.ALIAS, encoding="utf-8")).items()
                        if not k.startswith("_")}
        self.pool_size = pool_size
        self._qv = {}

    # ---------- 查询处理 ----------

    def expand(self, query):
        extra = [v for k, vs in self.aliases.items() if k in query for v in vs]
        return query + (" " + " ".join(dict.fromkeys(extra)) if extra else "")

    def tokens(self, query):
        return tok(self.expand(query))

    def _qvec(self, query):
        if query not in self._qv:
            self._qv[query] = vec_model().encode([query], normalize_embeddings=True)[0]
        return self._qv[query]

    # ---------- 两路召回 ----------

    def bm25_top(self, query, k=10):
        return [(i, s) for s, i in self.bm25.score(self.expand(query), name_weight=0.8)[:k]]

    def vec_top(self, query, k=10):
        sims = self.vectors @ self._qvec(self.expand(query))
        idx = np.argsort(-sims)[:k]
        return [(int(i), float(sims[i])) for i in idx]

    # ---------- 两路合并 + 重排 ----------

    def fuse(self, query):
        """两路各取前 10，合并去重成一个候选池。

        不做任何融合加权：候选池一共十几条，谁排前面不影响最终结果——
        排序全部交给下面的重排模型统一打分（实测有无融合加权，指标完全一致）。
        """
        pool = {}
        for tag, lst in (("bm25", self.bm25_top(query)), ("vec", self.vec_top(query))):
            for i, s in lst:
                c = pool.get(i)
                if c is None:
                    d = self.docs[i]
                    c = pool[i] = Cand(i, d["item"], d["kind"], d["text"],
                                       d.get("url", ""), d.get("dept", ""))
                setattr(c, tag, s)
        return list(pool.values())

    def rerank(self, query, cands):
        scores = rerank_scores(self.expand(query), [c.text for c in cands])
        for c, s in zip(cands, scores):
            c.rerank = float(s)
        return sorted(cands, key=lambda c: -c.rerank)

    def search(self, query, top_k=5):
        fused = self.fuse(query)
        reranked = self.rerank(query, fused) if fused else []
        trace = {
            "expanded": self.expand(query),
            "tokens": self.tokens(query),
            "bm25": [(self.docs[i]["item"], self.docs[i]["kind"], s)
                     for i, s in self.bm25_top(query)],
            "vec": [(self.docs[i]["item"], self.docs[i]["kind"], s)
                    for i, s in self.vec_top(query)],
            "fused": fused,
            "reranked": reranked,
        }
        return reranked[:top_k], trace


def uniq_items(cands, n=3):
    out = []
    for c in cands:
        if c.item not in out:
            out.append(c.item)
        if len(out) >= n:
            break
    return out


KIND_ORDER = ("概览", "受理条件", "申请材料", "办理流程", "设定依据")


def build_evidence(retriever, cands, notice=None, n=4):
    """按事项聚合证据：公告优先，然后按「概览—受理条件—申请材料—办理流程—设定依据」
    的顺序取同一个事项的知识块。任务书的切块规则就是这么定的，这样生成的答案
    才能一次拿到办理地点、时限和材料，不会缺胳膊少腿。
    """
    ev = []
    if notice:
        ev.append({"item": notice["item_name"] or "通知公告",
                   "kind": "通知公告",
                   "text": "【%s】%s" % (notice["title"], notice["body"]),
                   "url": "", "dept": notice.get("publisher", "")})

    if cands:
        item = cands[0].item
        by_kind = {}
        for d in retriever.docs:
            if d["item"] == item and d["kind"] not in by_kind:
                by_kind[d["kind"]] = d
        for kind in KIND_ORDER:
            if len(ev) >= n:
                break
            d = by_kind.get(kind)
            if not d:
                continue
            ev.append({"item": d["item"], "kind": d["kind"], "text": d["text"],
                       "url": d.get("url", ""), "dept": d.get("dept", "")})

    for c in cands:                      # 还不够就按重排顺序补
        if len(ev) >= n:
            break
        if any(e["item"] == c.item and e["kind"] == c.kind for e in ev):
            continue
        ev.append({"item": c.item, "kind": c.kind, "text": c.text,
                   "url": c.url, "dept": c.dept})
    return ev
