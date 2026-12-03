"""拒答判定实验：比较「原始分数」与「查询词覆盖率」两种判据。"""
import json

from bm25 import BM25, tok

CHUNKS = r"E:\毕业设计\data\processed\chunks.jsonl"
GOLD = r"E:\毕业设计\data\gold\queries.jsonl"
ALIAS = r"E:\毕业设计\data\processed\aliases.json"

docs = [json.loads(l) for l in open(CHUNKS, encoding="utf-8")]
gold = [json.loads(l) for l in open(GOLD, encoding="utf-8")]
aliases = {k: v for k, v in json.load(open(ALIAS, encoding="utf-8")).items() if not k.startswith("_")}
bm = BM25(docs)


def expand(q):
    extra = []
    for k, vs in aliases.items():
        if k in q:
            extra.extend(vs)
    return q + (" " + " ".join(dict.fromkeys(extra)) if extra else "")


def probe(q):
    qs = tok(expand(q))
    s, i = bm.score(expand(q))[0]
    doc_tokens = set(tok(docs[i]["text"] + " " + docs[i]["item"]))
    if not qs:
        return s, 0.0, 0.0, docs[i]["item"]
    cov = sum(1 for t in qs if t in doc_tokens) / len(qs)
    # 按 idf 加权：生僻词命中才算真的命中
    tot = sum(bm.idf.get(t, 1.0) for t in qs) or 1.0
    wcov = sum(bm.idf.get(t, 1.0) for t in qs if t in doc_tokens) / tot
    return s, cov, wcov, docs[i]["item"]


ans = [g for g in gold if g["expect"]]
noans = [g for g in gold if not g["expect"]]

print(f"{'qid':4s} {'类型':4s} {'查询':16s} {'score':>6s} {'覆盖':>5s} {'加权':>5s}  最像")
for g in gold:
    s, cov, wcov, it = probe(g["query"])
    kind = "应拒" if not g["expect"] else "可答"
    print(f"{g['qid']:4s} {kind:4s} {g['query'][:16]:16s} {s:6.2f} {cov:5.2f} {wcov:5.2f}  {it[:20]}")

print("\n判据比较（拒答 = 判为无答案）")
for tau in (4.0, 5.0, 6.0, 8.0):
    ok = sum(1 for g in noans if probe(g["query"])[0] < tau)
    bad = sum(1 for g in ans if probe(g["query"])[0] < tau)
    print(f"  分数<{tau:4.1f}: 正确拒 {ok}/6, 误拒 {bad}/22")

for th in (0.6, 0.7, 0.8):
    ok = sum(1 for g in noans if probe(g["query"])[1] < th)
    bad = sum(1 for g in ans if probe(g["query"])[1] < th)
    print(f"  覆盖<{th:4.1f}: 正确拒 {ok}/6, 误拒 {bad}/22")

for th in (0.5, 0.6, 0.7, 0.8):
    ok = sum(1 for g in noans if probe(g["query"])[2] < th)
    bad = sum(1 for g in ans if probe(g["query"])[2] < th)
    print(f"  加权覆盖<{th:4.1f}: 正确拒 {ok}/6, 误拒 {bad}/22")