"""BM25 检索基线：jieba 分词 + 事项名加权。"""
import json
import math
import os
import re
import sys
from collections import Counter

import jieba

jieba.setLogLevel(20)

ROOT = r"E:\毕业设计"
CHUNKS = os.path.join(ROOT, "data", "processed", "chunks.jsonl")

STOP = set("的 了 和 与 及 或 在 是 有 为 对 中 等 个 我 你 他 这 那 吗 呢 吧 啊 要 怎么 如何 什么 可以 需要 怎么办 怎样 请问".split())


def tok(s):
    ws = [w.strip() for w in jieba.lcut(s) if w.strip() and w not in STOP]
    return [w for w in ws if len(w) > 1 or re.match(r"[0-9a-zA-Z]", w)]


class BM25:
    def __init__(self, docs, k1=1.5, b=0.75):
        self.docs = docs
        self.k1, self.b = k1, b
        self.tfs = [Counter(tok(d["text"])) for d in docs]
        self.lens = [sum(tf.values()) for tf in self.tfs]
        self.avgdl = sum(self.lens) / max(1, len(self.lens))
        df = Counter()
        for tf in self.tfs:
            df.update(tf.keys())
        N = len(docs)
        self.idf = {t: math.log(1 + (N - n + 0.5) / (n + 0.5)) for t, n in df.items()}

        # 事项名字段单独建索引：名字命中的权重应当高于正文命中
        self.ntfs = [Counter(tok(d.get("item", ""))) for d in docs]
        ndf = Counter()
        for tf in self.ntfs:
            ndf.update(tf.keys())
        self.nidf = {t: math.log(1 + (N - n + 0.5) / (n + 0.5)) for t, n in ndf.items()}

    def _bm25(self, tf, qs, idf, lens, avgdl):
        s = 0.0
        for t in qs:
            f = tf.get(t, 0)
            if not f:
                continue
            s += idf.get(t, 0) * f * (self.k1 + 1) / (
                f + self.k1 * (1 - self.b + self.b * lens / avgdl))
        return s

    def score(self, q, name_weight=0.8):
        qs = tok(q)
        out = []
        for i, tf in enumerate(self.tfs):
            s = self._bm25(tf, qs, self.idf, self.lens[i], self.avgdl)
            nlen = sum(self.ntfs[i].values()) or 1
            s += name_weight * self._bm25(self.ntfs[i], qs, self.nidf, nlen, 8.0)
            out.append((s, i))
        out.sort(reverse=True)
        return out


def main():
    docs = [json.loads(l) for l in open(CHUNKS, encoding="utf-8")]
    bm = BM25(docs)
    print(f"索引: {len(docs)} chunk, 词表 {len(bm.idf)}, 平均长度 {bm.avgdl:.0f}")

    queries = [
        "失业了能领多久失业金",
        "买房子提取公积金要什么材料",
        "护照多久能办下来",
        "生孩子领生育津贴怎么办",
        "公司没交社保怎么查",
        "教师资格证怎么认定",
        "港澳通行证在哪里办",
        "个体工商户怎么登记",
    ]
    for q in queries:
        res = bm.score(q)[:3]
        print(f"\nQ: {q}")
        for s, i in res:
            d = docs[i]
            print(f"   {s:5.2f} [{d['kind']}] {d['item'][:24]} | {d['text'][:46]}…")


if __name__ == "__main__":
    main()