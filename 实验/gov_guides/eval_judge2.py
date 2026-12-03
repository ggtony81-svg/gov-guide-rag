"""v2 评测：候选按事项聚合成完整内容，再用放宽口径判定。"""
import json
from collections import defaultdict

from judge import judge_v2

GOLD = r"E:\毕业设计\data\gold\queries.jsonl"
CANDS = r"E:\毕业设计\data\gold\judge_candidates.json"
CHUNKS = r"E:\毕业设计\data\processed\chunks.jsonl"
OUT = r"E:\毕业设计\data\gold\judge_results_v2.json"

gold = [json.loads(l) for l in open(GOLD, encoding="utf-8")]
cand_map = json.load(open(CANDS, encoding="utf-8"))
docs = [json.loads(l) for l in open(CHUNKS, encoding="utf-8")]

by_item = defaultdict(list)
for d in docs:
    by_item[d["item"]].append(d)

ORDER = ["概览", "受理条件", "申请材料", "办理流程", "设定依据"]


def item_text(item):
    """同一事项的块按固定顺序拼接，让模型看到完整办事信息。"""
    chunks = sorted(by_item[item], key=lambda d: ORDER.index(d["section"])
                    if d.get("section") in ORDER else 99)
    return " ".join(c["text"] for c in chunks)[:700]


print("复核事项聚合：")
for g in gold[:2]:
    items = list(dict.fromkeys(c["item"] for c in cand_map[g["qid"]]))
    for it in items:
        print(f"  {it[:24]:24s} 字数={len(item_text(it))}")

rows = []
for g in gold:
    items = list(dict.fromkeys(c["item"] for c in cand_map[g["qid"]]))[:3]
    cands = [{"item": it, "text": item_text(it)} for it in items]
    votes = [judge_v2(g["query"], cands, attempt=a) for a in range(3)]
    can = sum(1 for v in votes if v["can_answer"])
    chosen = next((v["choice"] for v in votes if v["can_answer"]), None)
    picked = None
    if chosen:
        try:
            picked = items[int(chosen) - 1]
        except (ValueError, IndexError, TypeError):
            picked = None
    rows.append({"qid": g["qid"], "type": g["type"], "query": g["query"],
                 "expect": g["expect"], "can_answer": can >= 2, "picked": picked,
                 "agree": max(can, 3 - can) / 3, "reason": votes[0]["reason"]})
    print(f"  {g['qid']} {g['query'][:14]:14s} 答={can >= 2} 选了={str(picked)[:22]}")

json.dump(rows, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

pos = [r for r in rows if r["expect"]]
neg = [r for r in rows if not r["expect"]]
print("\nv2 结果")
print(f"  正确拒 {sum(1 for r in neg if not r['can_answer'])}/{len(neg)}")
print(f"  误拒   {sum(1 for r in pos if not r['can_answer'])}/{len(pos)}")
print(f"  P@1    {sum(1 for r in pos if r['can_answer'] and r['picked'] in r['expect'])/len(pos):.3f}")
print(f"  一致率 {sum(r['agree'] for r in rows)/len(rows):.3f}")

print("\n仍误拒的：")
for r in pos:
    if not r["can_answer"]:
        print(f"  {r['qid']} {r['query'][:16]:16s} {r['reason'][:44]}")
print("\n仍漏判的：")
for r in neg:
    if r["can_answer"]:
        print(f"  {r['qid']} {r['query'][:16]:16s} 选了 {str(r['picked'])[:22]}")