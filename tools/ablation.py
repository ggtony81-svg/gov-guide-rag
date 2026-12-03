"""消融实验：A 组（固定长度切块）基线。

B/C/D/E 组的数字来自正式工程（结构化切块 + 两路召回 + 重排 + 别名），
由 tools/selftest_rag.py 复现；这里补 A 组——同样的检索与重排，只把切块换成
「按 300 字硬切」，用来回答第 6 章那个问题：结构化切块到底值多少。

    python tools/ablation.py

产出：data/eval/ablation_A.json，并打印与 B 组的对照。
"""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import numpy as np

from app.core import config
from app.rag.bm25 import BM25
from app.rag.rerank import rerank_scores
from app.rag import vect

KIND_ORDER = ("概览", "受理条件", "申请材料", "办理流程", "设定依据")
WINDOW = 300          # A 组：固定长度，无重叠
FIELD_MARKS = {"办理地点": "办理地点：", "办理时限": "承诺办结时限：", "申请材料": "申请材料"}


def build_fixed_chunks():
    """把每个事项的五类块拼起来，再按 300 字硬切。"""
    rows = [json.loads(line) for line in open(config.CHUNKS, encoding="utf-8") if line.strip()]
    by_item = {}
    for r in rows:
        by_item.setdefault(r["item"], {})[r["kind"]] = r
    out = []
    for item, kinds in by_item.items():
        text = " ".join(kinds[k]["text"] for k in KIND_ORDER if k in kinds)
        base = next(iter(kinds.values()))
        for i in range(0, len(text), WINDOW):
            piece = text[i:i + WINDOW]
            if len(piece) < 40:          # 尾巴太短不单独成块
                continue
            out.append({"item": item, "kind": "固定长度", "text": piece,
                        "url": base.get("url", ""), "dept": base.get("dept", "")})
    return out


def search(query, docs, bm25, vectors, aliases, top_k=5):
    expanded = query + " " + " ".join(
        v for k, vs in aliases.items() if k and k in query for v in vs)
    bm25_hits = [(i, s) for s, i in bm25.score(expanded)[:10]]
    qv = vect.encode_queries([expanded])[0]
    sims = vectors @ qv
    vec_hits = [(int(i), float(sims[i])) for i in np.argsort(-sims)[:10]]

    pool = {}
    for i, _ in bm25_hits + vec_hits:
        pool.setdefault(i, docs[i])
    cand = list(pool.values())
    scores = rerank_scores(expanded, [c["text"] for c in cand])
    order = sorted(zip(cand, scores), key=lambda x: -x[1])
    return [(c["item"], c["text"], float(s)) for c, s in order[:top_k]]


def coverage(texts):
    joined = "\n".join(texts)
    return {k: (mark in joined) for k, mark in FIELD_MARKS.items()}


def main():
    t0 = time.time()
    docs = build_fixed_chunks()
    print("A 组切块：%d 条（窗口 %d 字，来自 %d 个事项）"
          % (len(docs), WINDOW, len({d["item"] for d in docs})))

    bm25 = BM25(docs)
    texts = ["%s。%s" % (d["item"], d["text"]) for d in docs]
    vectors = vect.model().encode(texts, batch_size=32, normalize_embeddings=True,
                                  convert_to_numpy=True, show_progress_bar=False)
    aliases = {k: v for k, v in json.load(open(config.ALIAS, encoding="utf-8")).items()
               if not k.startswith("_")}

    gold = [json.loads(line) for line in open(config.GOLD, encoding="utf-8") if line.strip()]
    answerable = [g for g in gold if g["expect"]]

    p1 = r5 = mrr = 0.0
    cov = {k: 0 for k in FIELD_MARKS}
    lat = []
    misses = []
    for g in answerable:
        t = time.time()
        hits = search(g["query"], docs, bm25, vectors, aliases)
        lat.append(time.time() - t)
        items = []
        for item, _, _ in hits:
            if item not in items:
                items.append(item)
        hit1 = bool(items) and items[0] in g["expect"]
        hit5 = any(it in g["expect"] for it in items)
        rr = 0.0
        for rank, it in enumerate(items, 1):
            if it in g["expect"]:
                rr = 1.0 / rank
                break
        p1 += hit1
        r5 += hit5
        mrr += rr
        if not hit1:
            misses.append((g["qid"], g["query"], items[:3]))
        for k, ok in coverage([h[1] for h in hits[:4]]).items():
            cov[k] += int(ok)

    n = len(answerable)
    lat.sort()
    result = {
        "group": "A 固定长度切块",
        "chunks": len(docs),
        "window": WINDOW,
        "n": n,
        "P@1": round(p1 / n, 3),
        "R@5": round(r5 / n, 3),
        "MRR": round(mrr / n, 3),
        "field_coverage": {k: round(v / n, 3) for k, v in cov.items()},
        "latency_p50_s": round(lat[len(lat) // 2], 2),
        "latency_p95_s": round(lat[min(len(lat) - 1, int(len(lat) * 0.95))], 2),
        "misses": misses[:8],
        "baseline_B": {"P@1": 0.981, "R@5": 1.000, "MRR": 0.990,
                       "field_coverage": {"办理地点": 1.0, "办理时限": 1.0, "申请材料": 1.0}},
        "elapsed_s": round(time.time() - t0, 1),
    }
    out = config.DATA / "eval" / "ablation_A.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")

    print("A 组：P@1=%.3f  R@5=%.3f  MRR=%.3f" % (result["P@1"], result["R@5"], result["MRR"]))
    print("B 组：P@1=0.981  R@5=1.000  MRR=0.990（tools/selftest_rag.py）")
    print("字段覆盖 A：%s" % result["field_coverage"])
    print("未命中前 3 例：", misses[:3])
    print("耗时 %.1fs -> %s" % (result["elapsed_s"], out))


if __name__ == "__main__":
    main()