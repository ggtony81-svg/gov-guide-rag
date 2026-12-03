"""金标评测：P@1 / Recall@5 / MRR / 拒答准确率。"""
import json
import sys

from bm25 import BM25, tok

CHUNKS = r"E:\毕业设计\data\processed\chunks.jsonl"
GOLD = r"E:\毕业设计\data\gold\queries.jsonl"
TAU = float(sys.argv[1]) if len(sys.argv) > 1 else 6.0

docs = [json.loads(l) for l in open(CHUNKS, encoding="utf-8")]
gold = [json.loads(l) for l in open(GOLD, encoding="utf-8")]
bm = BM25(docs)

p1 = r5 = mrr = 0.0
ans = [g for g in gold if g["expect"]]
noans = [g for g in gold if not g["expect"]]
rows = []

for g in ans:
    res = bm.score(g["query"])[:5]
    items = [docs[i]["item"] for _, i in res]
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
    rows.append((g["qid"], g["type"], g["query"], items[0] if items else "-", hit1, hit5, rr))

print(f"{'qid':4s} {'类型':6s} {'查询':22s} {'Top1':26s} P@1 R@5  RR")
for qid, typ, q, top1, h1, h5, rr in rows:
    print(f"{qid:4s} {typ:6s} {q[:22]:22s} {top1[:26]:26s} {h1:3d} {h5:3d} {rr:.2f}")

n = len(ans)
print(f"\n可答 {n} 条：P@1={p1/n:.3f}  Recall@5={r5/n:.3f}  MRR={mrr/n:.3f}")

print("\n无答案样本的 Top1 分数（用于定拒答阈值 τ）：")
for g in noans:
    s, i = bm.score(g["query"])[0]
    print(f"  {g['qid']} {g['query'][:16]:16s} score={s:5.2f}  最像：{docs[i]['item'][:22]}")

correct_reject = sum(1 for g in noans if bm.score(g["query"])[0][0] < TAU)
print(f"\n拒答准确率 (τ={TAU})：{correct_reject}/{len(noans)}")

ans_top1 = sorted(bm.score(g["query"])[0][0] for g in ans)
print(f"可答样本 Top1 分数区间：{ans_top1[0]:.2f} ~ {ans_top1[-1]:.2f}")