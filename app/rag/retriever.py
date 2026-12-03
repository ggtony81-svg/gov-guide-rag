"""检索主链路：别名扩展 → BM25 + 向量两路召回 → 并集 → CrossEncoder 重排。

顺序就是答辩要讲的那四步。两路结果直接取并集不比权重：候选池只有十几条，
最终排序由重排统一决定，加了加权指标一个数字都没变（11/14 实测，见技术清单）。

数据以 MySQL 为准；库还没建时退回 chunks.jsonl，保证脚本单独也能跑。
"""
import json
import threading
from dataclasses import dataclass, field

import numpy as np

from app.core import config, db
from app.rag import vect
from app.rag.bm25 import BM25, tok
from app.rag.rerank import rerank_scores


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
    rrf: float = 0.0          # 只给消融用：关掉重排时按倒数排名融合排序

    def to_dict(self, with_text=True):
        d = {"idx": self.idx, "item": self.item, "kind": self.kind,
             "dept": self.dept, "url": self.url,
             "bm25": round(self.bm25, 3), "vec": round(self.vec, 4),
             "rerank": round(self.rerank, 4)}
        if with_text:
            d["text"] = self.text
        return d


def load_chunks():
    """知识块：MySQL 优先，空库时读文件。"""
    try:
        rows = db.query("SELECT id, item_name AS item, kind, text, url, dept "
                        "FROM chunk ORDER BY id")
        if rows:
            return rows
    except Exception:
        pass
    with open(config.CHUNKS, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def load_aliases():
    """别名：MySQL 优先（管理员可在后台改），空库时读文件。"""
    try:
        rows = db.query("SELECT term, expansions FROM alias")
        if rows:
            return {r["term"]: json.loads(r["expansions"]) for r in rows}
    except Exception:
        pass
    raw = json.load(open(config.ALIAS, encoding="utf-8"))
    return {k: v for k, v in raw.items() if not k.startswith("_")}


class Retriever:
    def __init__(self, use_bm25=True, use_vec=True, use_rerank=True, use_alias=True):
        # 四个开关只给消融实验用；正式服务一律走默认值（全开）
        self.use_bm25 = use_bm25
        self.use_vec = use_vec
        self.use_rerank = use_rerank
        self.use_alias = use_alias
        self.docs = load_chunks()
        self.vectors = vect.load_vectors()
        if len(self.vectors) != len(self.docs):
            raise RuntimeError("向量 %d 条与知识块 %d 条对不上，先重建索引"
                               % (len(self.vectors), len(self.docs)))
        self.bm25 = BM25(self.docs)
        self.aliases = load_aliases()
        self._qv = {}
        self._lock = threading.Lock()

    # ---------- 查询处理 ----------
    def expand(self, query):
        """口语补全：「失业金」→「失业保险金」。命中别名才扩，不命中原样返回。"""
        if not self.use_alias:
            return query
        extra = [v for k, vs in self.aliases.items() if k and k in query for v in vs]
        return query + (" " + " ".join(dict.fromkeys(extra)) if extra else "")

    def tokens(self, query):
        return tok(self.expand(query))

    def _qvec(self, query):
        if query not in self._qv:
            if len(self._qv) > 2000:      # 简易上限，防演示时无限涨
                self._qv.clear()
            self._qv[query] = vect.encode_queries([query])[0]
        return self._qv[query]

    # ---------- 两路召回 ----------
    def bm25_top(self, query, k=10):
        if not self.use_bm25:
            return []
        return [(i, s) for s, i in self.bm25.score(self.expand(query),
                                                   name_weight=config.NAME_WEIGHT)[:k]]

    def vec_top(self, query, k=10):
        if not self.use_vec:
            return []
        sims = self.vectors @ self._qvec(self.expand(query))
        idx = np.argsort(-sims)[:k]
        return [(int(i), float(sims[i])) for i in idx]

    # ---------- 合并 + 重排 ----------
    def fuse(self, query):
        pool = {}
        for tag, lst in (("bm25", self.bm25_top(query, config.BM25_TOP_K)),
                         ("vec", self.vec_top(query, config.VEC_TOP_K))):
            for rank, (i, s) in enumerate(lst):
                c = pool.get(i)
                if c is None:
                    d = self.docs[i]
                    c = pool[i] = Cand(i, d["item"], d["kind"], d["text"],
                                       d.get("url", ""), d.get("dept", ""))
                c.rrf += 1.0 / (60 + rank + 1)   # 仅供关掉重排时排序
                setattr(c, tag, s)
        return list(pool.values())

    def rerank(self, query, cands):
        scores = rerank_scores(self.expand(query), [c.text for c in cands])
        for c, s in zip(cands, scores):
            c.rerank = float(s)
        return sorted(cands, key=lambda c: -c.rerank)

    def search(self, query, top_k=None):
        top_k = top_k or config.RERANK_TOP_K
        with self._lock:                       # 模型编码不是线程安全的，串行一下
            fused = self.fuse(query)
            if self.use_rerank:
                ranked = self.rerank(query, fused) if fused else []
            else:
                ranked = sorted(fused, key=lambda c: -c.rrf)
        trace = {
            "expanded": self.expand(query),
            "tokens": self.tokens(query),
            "bm25": [(self.docs[i]["item"], self.docs[i]["kind"], round(s, 3))
                     for i, s in self.bm25_top(query, config.BM25_TOP_K)],
            "vec": [(self.docs[i]["item"], self.docs[i]["kind"], round(s, 4))
                    for i, s in self.vec_top(query, config.VEC_TOP_K)],
            "merged": len(fused),
        }
        return ranked[:top_k], trace


_R = None
_LOCK = threading.Lock()


def get_retriever():
    global _R
    if _R is None:
        with _LOCK:
            if _R is None:
                _R = Retriever()
    return _R


def reload():
    """管理员重建索引 / 改完别名后调用。"""
    global _R
    with _LOCK:
        _R = Retriever()
    return _R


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
    """按事项聚合证据：公告优先，再按「概览→受理条件→申请材料」取同一事项的块。

    为什么要聚合而不是直接截前 3 条：一次问答至少要回答「在哪办、多久、带什么」，
    碎片式取块会缺胳膊少腿（11/13 实测，见工程日志）。
    """
    ev = []
    if notice:
        ev.append({"item": notice.get("item_name") or "通知公告",
                   "kind": "通知公告",
                   "text": "【%s】%s" % (notice.get("title", ""), notice.get("body", "")),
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
            if d:
                ev.append({"item": d["item"], "kind": d["kind"], "text": d["text"],
                           "url": d.get("url", ""), "dept": d.get("dept", "")})
    for c in cands:
        if len(ev) >= n:
            break
        if any(e["item"] == c.item and e["kind"] == c.kind for e in ev):
            continue
        ev.append({"item": c.item, "kind": c.kind, "text": c.text,
                   "url": c.url, "dept": c.dept})
    return ev