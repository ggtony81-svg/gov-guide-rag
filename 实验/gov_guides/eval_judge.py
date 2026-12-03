"""LLM 拒答判定评测：64 条金标，三条判据对比。"""
import json
import os
import time
from collections import Counter

from judge import judge
from pipeline import GuidePipeline

GOLD = r"E:\毕业设计\data\gold\queries.jsonl"
CANDS = r"E:\毕业设计\data\gold\judge_candidates.json"
FEATS = r"E:\毕业设计\data\gold\reject_features.json"

gold = [json.loads(l) for l in open(GOLD, encoding="utf-8")]

# 1) 候选只算一次
if os.path.exists(CANDS):
    cand_map = json.load(open(CANDS, encoding="utf-8"))
    print(f"候选缓存命中 {len(cand_map)}")
else:
    print("计算候选（重排较慢）...")
    p = GuidePipeline()
    cand_map = {}
    t0 = time.time()
    for g in gold:
        res = p.search(g["query"], top_k=3)
        cand_map[g["qid"]] = [{"item": c.chunk.item, "text": c.chunk.text,
                               "score": round(c.rerank_score, 3)} for c in res]
        print(f"  {g['qid']} {g['query'][:16]:16s} -> {res[0].chunk.item[:22] if res else '-'}")
    json.dump(cand_map, open(CANDS, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"候选完成 {time.time()-t0:.0f}s")

# 2) 每条问 3 次取多数
print("\nLLM 判定中...")
t0 = time.time()
rows = []
for g in gold:
    votes = []
    for a in range(3):
        r = judge(g["query"], cand_map[g["qid"]], attempt=a)
        votes.append(r)
    can = sum(1 for v in votes if v["can_answer"])
    agree = max(can, 3 - can) / 3
    choice = next((v["choice"] for v in votes if v["can_answer"]), None)
    picked = None
    if choice:
        try:
            picked = cand_map[g["qid"]][int(choice) - 1]["item"]
        except (ValueError, IndexError, TypeError):
            picked = None
    rows.append({"qid": g["qid"], "type": g["type"], "query": g["query"],
                 "expect": g["expect"], "can_answer": can >= 2,
                 "agree": agree, "picked": picked,
                 "reason": votes[0]["reason"]})
    print(f"  {g['qid']} {g['query'][:14]:14s} 答={can >= 2} 一致={agree:.2f} 选了={str(picked)[:20]}")
print(f"判定完成 {time.time()-t0:.0f}s")

json.dump(rows, open(r"E:\毕业设计\data\gold\judge_results.json", "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)

# 3) 指标
pos = [r for r in rows if r["expect"]]
neg = [r for r in rows if not r["expect"]]
correct_reject = sum(1 for r in neg if not r["can_answer"])
false_reject = sum(1 for r in pos if not r["can_answer"])
picked_ok = sum(1 for r in pos if r["can_answer"] and r["picked"] in r["expect"])
p1_after = sum(1 for r in pos if r["can_answer"] and r["picked"] in r["expect"]) / len(pos)

print("\n" + "=" * 52)
print("LLM 判定结果")
print("=" * 52)
print(f"  正确拒答   {correct_reject}/{len(neg)}")
print(f"  误拒       {false_reject}/{len(pos)}")
print(f"  P@1（判定后）{p1_after:.3f}")
print(f"  平均一致率 {sum(r['agree'] for r in rows)/len(rows):.3f}")
print(f"  判定失败/空 {sum(1 for r in rows if r['can_answer'] and r['picked'] is None)}")

feats = json.load(open(FEATS, encoding="utf-8"))
r_ok = sum(1 for r in neg if feats[r["qid"]]["rerank"] < 0.6)
r_bad = sum(1 for r in pos if feats[r["qid"]]["rerank"] < 0.6)
c_ok = sum(1 for r in neg if feats[r["qid"]]["rerank"] < 0.6 or feats[r["qid"]]["item_sim"] < 0.6)
c_bad = sum(1 for r in pos if feats[r["qid"]]["rerank"] < 0.6 or feats[r["qid"]]["item_sim"] < 0.6)

print("\n" + "=" * 52)
print(f"{'判据':22s} {'正确拒':>7s} {'误拒':>6s}")
print(f"{'重排分数<0.6':22s} {r_ok:5d}/12 {r_bad:5d}/52")
print(f"{'分数+事项相似度':22s} {c_ok:5d}/12 {c_bad:5d}/52")
print(f"{'LLM 判定':22s} {correct_reject:5d}/12 {false_reject:5d}/52")

print("\n漏判（本该拒却答了）：")
for r in neg:
    if r["can_answer"]:
        print(f"  {r['qid']} {r['query'][:16]:16s} 选了 {str(r['picked'])[:22]}")
print("\n误拒（本该答却拒了）：")
for r in pos:
    if not r["can_answer"]:
        print(f"  {r['qid']} {r['query'][:16]:16s} {r['reason'][:40]}")