"""拒答评测（带缓存）：一次算完 64 条的重排分数并落盘，阈值分析再也不用重跑。"""
import json
import os

from bm25 import BM25
from rerank import rerank_scores

CHUNKS = r"E:\毕业设计\data\processed\chunks.jsonl"
GOLD = r"E:\毕业设计\data\gold\queries.jsonl"
ALIAS = r"E:\毕业设计\data\processed\aliases.json"
CACHE = r"E:\毕业设计\data\gold\rerank_cache.json"

docs = [json.loads(l) for l in open(CHUNKS, encoding="utf-8")]
gold = [json.loads(l) for l in open(GOLD, encoding="utf-8")]
aliases = {k: v for k, v in json.load(open(ALIAS, encoding="utf-8")).items() if not k.startswith("_")}
bm = BM25(docs)


def expand(q):
    extra = [v for k, vs in aliases.items() if k in q for v in vs]
    return q + (" " + " ".join(dict.fromkeys(extra)) if extra else "")


cache = json.load(open(CACHE, encoding="utf-8")) if os.path.exists(CACHE) else {}
todo = [g for g in gold if g["qid"] not in cache]
print(f"缓存命中 {len(cache)}，待算 {len(todo)}")

for g in todo:
    q = expand(g["query"])
    cands = bm.score(q)[:10]
    sc = rerank_scores(q, [docs[i]["text"] for _, i in cands])
    order = sorted(range(len(cands)), key=lambda x: -sc[x])
    cache[g["qid"]] = {
        "top1_score": sc[order[0]],
        "top5_items": [docs[cands[x][1]]["item"] for x in order[:5]],
        "top10_items": [docs[i]["item"] for _, i in cands],
    }
    print(f"  {g['qid']} {g['query'][:16]:16s} {sc[order[0]]:.3f}")

json.dump(cache, open(CACHE, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

ans = [g for g in gold if g["expect"]]
noans = [g for g in gold if not g["expect"]]
print(f"\n可答 {len(ans)}，无答案 {len(noans)}")
print(f"可答 top1 分数：最低 {min(cache[g['qid']]['top1_score'] for g in ans):.3f}")
print(f"无答案 top1 分数：最高 {max(cache[g['qid']]['top1_score'] for g in noans):.3f}")

print("\n拒答阈值扫描：")
for tau in (0.3, 0.4, 0.5, 0.6, 0.7, 0.8):
    ok = sum(1 for g in noans if cache[g["qid"]]["top1_score"] < tau)
    bad = sum(1 for g in ans if cache[g["qid"]]["top1_score"] < tau)
    print(f"  τ={tau:.1f}: 正确拒 {ok}/{len(noans)}, 误拒 {bad}/{len(ans)}")

miss = [(g["qid"], g["query"], cache[g["qid"]]["top1_score"]) for g in noans
        if cache[g["qid"]]["top1_score"] >= 0.7]
print("\n漏判（分数 >= 0.7，本该拒却没拒）：")
for qid, q, s in miss:
    print(f"  {qid} {q[:20]:20s} {s:.3f}")