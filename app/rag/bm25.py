"""BM25：jieba 分词 + 事项名加权。

自研环节之一。用现成库当然更快，但答辩要说清「哪部分是你做的」，
所以词频、逆文档频率、长度归一化都在这里手写，公式对应论文 2.x 节。
"""
import math
import re
from collections import Counter

import jieba

jieba.setLogLevel(20)

# 停用词只删虚词，不删「办理/申请」——11/02 踩过坑：删了这两类词后，
# 事项名与正文的区分度下降，「怎么办」类问句的排序直接反了（见 05-踩坑记录 K-011）。
STOP = set("的 了 和 与 及 或 在 是 有 为 对 中 等 个 我 你 他 这 那 吗 呢 吧 啊 要 "
           "怎么 如何 什么 可以 需要 怎么办 怎样 请问".split())


def tok(s):
    ws = [w.strip() for w in jieba.lcut(s) if w.strip() and w not in STOP]
    return [w for w in ws if len(w) > 1 or re.match(r"[0-9a-zA-Z]", w)]


class BM25:
    """k1=1.5, b=0.75 是 Robertson 的常用取值，没调过参——调了要重跑消融。"""

    def __init__(self, docs, k1=1.5, b=0.75):
        self.docs = docs
        self.k1, self.b = k1, b
        self.tfs = [Counter(tok(d["text"])) for d in docs]
        self.lens = [sum(tf.values()) for tf in self.tfs]
        self.avgdl = sum(self.lens) / max(1, len(self.lens))
        df = Counter()
        for tf in self.tfs:
            df.update(tf.keys())
        n = len(docs)
        self.idf = {t: math.log(1 + (n - c + 0.5) / (c + 0.5)) for t, c in df.items()}

        # 事项名单建一份索引：名字里出现的词，命中权重应高于正文里的同一个词
        self.ntfs = [Counter(tok(d.get("item", ""))) for d in docs]
        ndf = Counter()
        for tf in self.ntfs:
            ndf.update(tf.keys())
        self.nidf = {t: math.log(1 + (n - c + 0.5) / (c + 0.5)) for t, c in ndf.items()}

    def _score(self, tf, qs, idf, length, avgdl):
        s = 0.0
        for t in qs:
            f = tf.get(t, 0)
            if not f:
                continue
            s += idf.get(t, 0) * f * (self.k1 + 1) / (
                f + self.k1 * (1 - self.b + self.b * length / avgdl))
        return s

    def score(self, q, name_weight=0.8):
        """返回 [(分数, 文档下标)]，降序。"""
        qs = tok(q)
        out = []
        for i, tf in enumerate(self.tfs):
            s = self._score(tf, qs, self.idf, self.lens[i], self.avgdl)
            nlen = sum(self.ntfs[i].values()) or 1
            s += name_weight * self._score(self.ntfs[i], qs, self.nidf, nlen, 8.0)
            out.append((s, i))
        out.sort(reverse=True)
        return out