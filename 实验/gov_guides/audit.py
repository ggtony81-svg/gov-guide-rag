"""前序工作审计：数据一致性、切块完整性、金标有效性、评测口径。"""
import json
from collections import Counter

CHUNKS = r"E:\毕业设计\data\processed\chunks.jsonl"
GUIDES = r"E:\毕业设计\data\gov_guides\jiangsu_suzhou\guides.jsonl"
GOLD = r"E:\毕业设计\data\gold\queries.jsonl"
ALIAS = r"E:\毕业设计\data\processed\aliases.json"

guides = [json.loads(l) for l in open(GUIDES, encoding="utf-8")]
chunks = [json.loads(l) for l in open(CHUNKS, encoding="utf-8")]
gold = [json.loads(l) for l in open(GOLD, encoding="utf-8")]
aliases = {k: v for k, v in json.load(open(ALIAS, encoding="utf-8")).items() if not k.startswith("_")}

print("=" * 60)
print("A. 数据一致性")
print("=" * 60)
print(f"指南数 {len(guides)}，chunk 数 {len(chunks)}")
codes = [g["task_code"] for g in guides]
dup = [c for c, n in Counter(codes).items() if n > 1]
print(f"重复 task_code: {len(dup)} {dup[:3]}")

mismatch = [(g.get("list_name"), g.get("事项名称")) for g in guides
            if g.get("list_name") and g.get("事项名称") and g["list_name"] != g["事项名称"]]
print(f"列表名与详情页名不一致: {len(mismatch)}")
for a, b in mismatch[:6]:
    print(f"   列表: {a[:30]}\n   详情: {b[:30]}")

for f in ("受理条件", "申请材料", "办理流程", "承诺办结时限", "办理地点", "咨询方式", "设定依据"):
    n = sum(1 for g in guides if g.get(f))
    print(f"  非空 {f}: {n}/{len(guides)}")

print("\n" + "=" * 60)
print("B. 切块完整性")
print("=" * 60)
item_set = {g["事项名称"] for g in guides}
chunk_items = {c["item"] for c in chunks}
print(f"指南事项 {len(item_set)}，chunk 覆盖事项 {len(chunk_items)}")
print(f"chunk 里有但指南没有的: {list(chunk_items - item_set)[:3]}")
print(f"指南有但没切出 chunk 的: {list(item_set - chunk_items)[:3]}")
empty = [c for c in chunks if not c["text"].strip()]
print(f"空 chunk: {len(empty)}")
per_item = Counter(c["item"] for c in chunks)
print(f"每事项块数: 最少 {min(per_item.values())}，最多 {max(per_item.values())}")
print(f"缺概览块的: {[i for i in item_set if per_item[i] == 0][:3]}")

print("\n" + "=" * 60)
print("C. 金标有效性")
print("=" * 60)
print(f"问题数 {len(gold)}，可答 {sum(1 for g in gold if g['expect'])}，无答案 {sum(1 for g in gold if not g['expect'])}")
bad = []
for g in gold:
    for e in g["expect"]:
        if e not in item_set:
            bad.append((g["qid"], e))
print(f"标注事项不在语料里的: {len(bad)} {bad[:5]}")
qdup = [q for q, n in Counter(g["query"] for g in gold).items() if n > 1]
print(f"重复问题: {len(qdup)}")
same = [g["qid"] for g in gold if g["query"] in chunk_items]
print(f"问题与事项名完全相同的（泄题）: {len(same)} {same[:3]}")

print("\n" + "=" * 60)
print("D. 别名表")
print("=" * 60)
print(f"词条 {len(aliases)}")
dead = [k for k in aliases if not any(k in g["query"] for g in gold)]
print(f"金标里从没用到的词条: {len(dead)} {dead[:8]}")
# 检查是否把整句话都扩成通用词
heavy = [k for k, vs in aliases.items() if any(len(v) <= 2 for v in vs)]
print(f"扩展词过短（<=2字）的词条: {heavy[:6]}")

print("\n" + "=" * 60)
print("E. 分词口径")
print("=" * 60)
import bm25 as B

for q in ("公积金贷款怎么申请", "失业保险金申领怎么办", "医保卡里的钱能取出来吗"):
    print(f"  {q} -> {B.tok(q)}")
print(f"停用词里包含: 办理={'办理' in B.STOP} 申请={'申请' in B.STOP} 提取={'提取' in B.STOP}")