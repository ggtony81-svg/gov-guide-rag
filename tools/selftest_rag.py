"""检索回归自测：在正式工程里重跑金标，指标必须和技术验证时一致。

    python tools/selftest_rag.py

基线（2026-11-13 技术验证）：P@1 0.981 / R@5 1.000 / MRR 0.990。
对不上就说明搬家搬坏了，先修这个再往下做。
"""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.core import config
from app.rag.retriever import get_retriever, uniq_items

BASELINE = {"p1": 0.981, "r5": 1.000, "mrr": 0.990}


def main():
    gold = [json.loads(line) for line in open(config.GOLD, encoding="utf-8") if line.strip()]
    answerable = [g for g in gold if g["expect"]]
    r = get_retriever()
    print("已加载：%d 块 / %d 向量 / %d 条别名"
          % (len(r.docs), len(r.vectors), len(r.aliases)))

    p1 = r5 = mrr = 0.0
    lat = []
    for g in answerable:
        t0 = time.time()
        cands, _ = r.search(g["query"], top_k=5)
        lat.append(time.time() - t0)
        items = uniq_items(cands, 5)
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
        if not hit1:
            print("  [未中] %s %s → %s" % (g["qid"], g["query"], items[:3]))

    n = len(answerable)
    lat.sort()
    p50 = lat[len(lat) // 2]
    p95 = lat[min(len(lat) - 1, int(len(lat) * 0.95))]
    got = {"p1": p1 / n, "r5": r5 / n, "mrr": mrr / n}

    print("\n可答 %d 条：P@1=%.3f  R@5=%.3f  MRR=%.3f"
          % (n, got["p1"], got["r5"], got["mrr"]))
    print("基线对照：P@1=%.3f  R@5=%.3f  MRR=%.3f" % (BASELINE["p1"], BASELINE["r5"], BASELINE["mrr"]))
    print("单条检索耗时：P50 %.2fs / P95 %.2fs" % (p50, p95))

    bad = [k for k in got if abs(got[k] - BASELINE[k]) > 0.002]
    if bad:
        print("\n不一致：%s —— 先查向量条数、切块顺序、别名是否全加载" % bad)
        return 1
    print("\n通过：正式工程里的检索与验证时一致")
    return 0


if __name__ == "__main__":
    sys.exit(main())