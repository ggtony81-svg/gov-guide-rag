"""消融 C/D/E：只动一个因素，看每一步值多少。

    python tools/ablation_groups.py

分组（B 见 tools/ablation.py，A 组是固定长度切块）：
    B  向量召回，按余弦排序（无 BM25、无重排、无别名）
    C  B + BM25 两路并集，按倒数排名融合排序（无重排、无别名）
    D  C + CrossEncoder 重排（无别名）
    E  D + 别名扩展（即正式系统）

C 组关掉重排时用 RRF 排序，只是为了给"无重排"一个可比的融合基线；
正式链路不用 RRF——重排已经统一决定顺序（见技术清单 11/14 记录）。
"""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.core import config
from app.rag.retriever import Retriever, build_evidence, uniq_items

GROUPS = {
    "B": dict(use_bm25=False, use_vec=True, use_rerank=False, use_alias=False),
    "C": dict(use_bm25=True, use_vec=True, use_rerank=False, use_alias=False),
    "D": dict(use_bm25=True, use_vec=True, use_rerank=True, use_alias=False),
    "E": dict(use_bm25=True, use_vec=True, use_rerank=True, use_alias=True),
}
FIELD_MARKS = {"办理地点": "办理地点：", "办理时限": "承诺办结时限：", "申请材料": "申请材料"}


def evaluate(r, gold):
    p1 = r5 = mrr = 0.0
    cov = {k: 0 for k in FIELD_MARKS}
    lat = []
    for g in gold:
        t0 = time.time()
        cands, _ = r.search(g["query"], top_k=5)
        lat.append(time.time() - t0)
        items = uniq_items(cands, 5)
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
        joined = "\n".join(e["text"] for e in build_evidence(r, cands, n=4))
        for k, mark in FIELD_MARKS.items():
            cov[k] += int(mark in joined)
    n = len(gold)
    lat.sort()
    return {
        "n": n,
        "P@1": round(p1 / n, 3),
        "R@5": round(r5 / n, 3),
        "MRR": round(mrr / n, 3),
        "field_coverage": {k: round(v / n, 3) for k, v in cov.items()},
        "p50_s": round(lat[len(lat) // 2], 2),
        "p95_s": round(lat[min(len(lat) - 1, int(len(lat) * 0.95))], 2),
    }


def main():
    gold = [json.loads(line) for line in open(config.GOLD, encoding="utf-8") if line.strip()]
    answerable = [g for g in gold if g["expect"]]

    out = {}
    for name, kwargs in GROUPS.items():
        t0 = time.time()
        r = Retriever(**kwargs)
        res = evaluate(r, answerable)
        res["elapsed_s"] = round(time.time() - t0, 1)
        res["config"] = kwargs
        out[name] = res
        print("%s 组：P@1=%.3f R@5=%.3f MRR=%.3f 覆盖=%s 用时 %.0fs"
              % (name, res["P@1"], res["R@5"], res["MRR"],
                 res["field_coverage"], res["elapsed_s"]))

    path = config.DATA / "eval" / "ablation_groups.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("已写入", path)


if __name__ == "__main__":
    main()