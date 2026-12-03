"""消融评测：别名 / 名称加权 / 重排，同时报 chunk 级与事项级指标。"""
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
ANS = [g for g in gold if g["expect"]]


def expand(q, on):
    if not on:
        return q
    extra = [v for k, vs in aliases.items() if k in q for v in vs]
    return q + (" " + " ".join(dict.fromkeys(extra)) if extra else "")


def topk(q, use_alias, name_w, k=10):
    return bm.score(expand(q, use_alias), name_weight=name_w)[:k]


def metrics(use_alias, name_w, use_rerank, item_level=True):
    p1 = r5 = mrr = 0.0
    for g in ANS:
        q = expand(g["query"], use_alias)
        cands = topk(g["query"], use_alias, name_w)
        if use_rerank:
            sc = rerank_scores(q, [docs[i]["text"] for _, i in cands])
            order = sorted(range(len(cands)), key=lambda x: -sc[x])
            ranked = [cands[x][1] for x in order]
        else:
            ranked = [i for _, i in cands]
        items = [docs[i]["item"] for i in ranked]
        if item_level:
            seen = []
            for it in items:
                if it not in seen:
                    seen.append(it)
                if len(seen) >= 5:
                    break
            items = seen
        else:
            items = items[:5]
        hit1 = 1 if items and items[0] in g["expect"] else 0
        hit5 = 1 if any(it in g["expect"] for it in items) else 0
        rr = next((1.0 / (r + 1) for r, it in enumerate(items) if it in g["expect"]), 0.0)
        p1 += hit1
        r5 += hit5
        mrr += rr
    n = len(ANS)
    return p1 / n, r5 / n, mrr / n


configs = [
    ("①BM25", False, 0.0, False),
    ("②+名称加权", False, 0.8, False),
    ("③+别名", True, 0.0, False),
    ("④+别名+名称加权", True, 0.8, False),
    ("⑤+别名+名称加权+重排", True, 0.8, True),
]

print(f"{'配置':26s} {'P@1':>6s} {'R@5':>6s} {'MRR':>6s}   （事项级去重）")
for name, ua, nw, rr in configs:
    t0 = time.time()
    p1, r5, mrr = metrics(ua, nw, rr, True)
    print(f"{name:26s} {p1:6.3f} {r5:6.3f} {mrr:6.3f}   ({time.time()-t0:.0f}s)")

print("\n同一配置 ⑤ 的两种统计口径：")
print(f"  chunk 级: {metrics(True, 0.8, True, False)[0]:.3f} / {metrics(True, 0.8, True, False)[1]:.3f} / {metrics(True, 0.8, True, False)[2]:.3f}")
print(f"  事项级:   {metrics(True, 0.8, True, True)[0]:.3f} / {metrics(True, 0.8, True, True)[1]:.3f} / {metrics(True, 0.8, True, True)[2]:.3f}")