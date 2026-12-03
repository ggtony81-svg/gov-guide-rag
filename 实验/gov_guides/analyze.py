"""分析扩集后的失败样本：哪条没答对、分类型表现如何。"""
import json
from collections import defaultdict

GOLD = r"E:\毕业设计\data\gold\queries.jsonl"
CACHE = r"E:\毕业设计\data\gold\rerank_cache.json"

gold = [json.loads(l) for l in open(GOLD, encoding="utf-8")]
cache = json.load(open(CACHE, encoding="utf-8"))

by_type = defaultdict(lambda: [0, 0, 0.0])
print(f"{'qid':4s} {'类型':5s} {'查询':20s} {'Top1':30s} {'分':>5s} 结果")
for g in gold:
    c = cache[g["qid"]]
    if not g["expect"]:
        continue
    top5 = c["top5_items"]
    hit1 = 1 if top5 and top5[0] in g["expect"] else 0
    hit5 = 1 if any(it in g["expect"] for it in top5) else 0
    rr = next((1.0 / (r + 1) for r, it in enumerate(top5) if it in g["expect"]), 0.0)
    t = by_type[g["type"]]
    t[0] += hit1
    t[1] += hit5
    t[2] += rr
    if not hit1:
        print(f"{g['qid']:4s} {g['type']:5s} {g['query'][:20]:20s} {top5[0][:30]:30s} "
              f"{c['top1_score']:5.2f} P@1=0 R@5={hit5}")

print("\n分类型（可答）:")
for typ, (h1, h5, rr) in by_type.items():
    n = sum(1 for g in gold if g["type"] == typ and g["expect"])
    print(f"  {typ:5s} n={n:2d}  P@1={h1/n:.3f}  R@5={h5/n:.3f}  MRR={rr/n:.3f}")

print("\n无答案样本（应按分数拒答）:")
for g in gold:
    if g["expect"]:
        continue
    print(f"  {g['qid']} {g['query'][:18]:18s} {cache[g['qid']]['top1_score']:5.2f}  "
          f"最像={cache[g['qid']]['top5_items'][0][:24]}")