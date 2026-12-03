"""拒答信号探查：重排分数 + 与事项名的语义相似度，看能否分开可答/无答案。"""
import json

import numpy as np

from vec import model

GOLD = r"E:\毕业设计\data\gold\queries.jsonl"
CACHE = r"E:\毕业设计\data\gold\rerank_cache.json"
CHUNKS = r"E:\毕业设计\data\processed\chunks.jsonl"

gold = [json.loads(l) for l in open(GOLD, encoding="utf-8")]
cache = json.load(open(CACHE, encoding="utf-8"))
docs = [json.loads(l) for l in open(CHUNKS, encoding="utf-8")]
items = sorted({d["item"] for d in docs})

m = model()
item_vecs = m.encode(items, normalize_embeddings=True)
q_vecs = m.encode([g["query"] for g in gold], normalize_embeddings=True)
sims = q_vecs @ item_vecs.T
best_sim = sims.max(axis=1)
best_item = [items[i] for i in sims.argmax(axis=1)]

rows = []
for g, s, bi in zip(gold, best_sim, best_item):
    rows.append((g["qid"], g["type"], g["query"], bool(g["expect"]),
                 cache[g["qid"]]["top1_score"], float(s), bi))

print(f"{'qid':4s} {'类型':4s} {'查询':16s} {'重排':>5s} {'事项相似':>6s}  最像的事项")
for qid, typ, q, ok, sc, s, bi in rows:
    flag = "  " if ok else "× "
    print(f"{flag}{qid:4s} {typ:4s} {q[:16]:16s} {sc:5.2f} {s:6.3f}  {bi[:24]}")

pos = [r for r in rows if r[3]]
neg = [r for r in rows if not r[3]]
print(f"\n可答 事项相似度: 最低 {min(r[5] for r in pos):.3f}  最高 {max(r[5] for r in pos):.3f}")
print(f"无答案 事项相似度: 最低 {min(r[5] for r in neg):.3f}  最高 {max(r[5] for r in neg):.3f}")

print("\n只看事项相似度阈值：")
for th in (0.50, 0.55, 0.60, 0.65, 0.70):
    ok = sum(1 for r in neg if r[5] < th)
    bad = sum(1 for r in pos if r[5] < th)
    print(f"  <{th:.2f}: 正确拒 {ok}/12, 误拒 {bad}/52")

print("\n组合判据（重排分<τ1 或 相似度<τ2）：")
for t1, t2 in ((0.5, 0.60), (0.6, 0.60), (0.6, 0.65), (0.7, 0.65), (0.8, 0.65)):
    ok = sum(1 for r in neg if r[4] < t1 or r[5] < t2)
    bad = sum(1 for r in pos if r[4] < t1 or r[5] < t2)
    print(f"  分数<{t1} 或 相似<{t2}: 正确拒 {ok}/12, 误拒 {bad}/52")

json.dump({r[0]: {"rerank": r[4], "item_sim": r[5], "best_item": r[6]} for r in rows},
          open(r"E:\毕业设计\data\gold\reject_features.json", "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)