#!/usr/bin/env python3
"""Basic retrieval over function-level chunks: BM25, TF-IDF, or hybrid.

Usage:
    python src/retrieve.py data/index/flask_chunks.jsonl "how does request context work" -k 5
"""

import argparse
import json
import math
import re
import sys
from collections import Counter
from pathlib import Path

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

TOKEN_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*|\d+")


def tokenize(text: str):
    tokens = []
    for match in TOKEN_RE.finditer(text):
        raw = match.group(0)
        tokens.append(raw.lower())
        for part in re.split(r"_|(?<=[a-z])(?=[A-Z])", raw):
            if part and part.lower() != raw.lower():
                tokens.append(part.lower())
    return tokens


class BM25:
    def __init__(self, texts, k1=1.5, b=0.75):
        self.k1 = k1
        self.b = b
        self.docs = [Counter(tokenize(t)) for t in texts]
        self.doc_len = [sum(d.values()) for d in self.docs]
        self.avgdl = sum(self.doc_len) / max(len(self.doc_len), 1)
        self.N = len(self.docs)
        df = Counter()
        for doc in self.docs:
            df.update(doc.keys())
        self.idf = {
            term: math.log(1 + (self.N - freq + 0.5) / (freq + 0.5))
            for term, freq in df.items()
        }

    def scores(self, query: str):
        q = tokenize(query)
        result = np.zeros(self.N, dtype=float)
        for i, doc in enumerate(self.docs):
            dl = self.doc_len[i]
            for term in q:
                tf = doc.get(term, 0)
                if not tf:
                    continue
                idf = self.idf.get(term, 0.0)
                denom = tf + self.k1 * (1 - self.b + self.b * dl / self.avgdl)
                result[i] += idf * tf * (self.k1 + 1) / denom
        return result


def load_chunks(path: Path):
    chunks = []
    with path.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                chunks.append(json.loads(line))
    return chunks


def chunk_text(chunk):
    return "\n".join(
        part for part in [
            chunk.get("qualname", ""),
            chunk.get("docstring", ""),
            chunk.get("source", "")[:4000],
        ] if part
    )


def normalize(scores):
    lo = float(np.min(scores))
    hi = float(np.max(scores))
    if hi - lo < 1e-9:
        return np.zeros_like(scores)
    return (scores - lo) / (hi - lo)


def rrf(scores_list, k=60):
    """Reciprocal rank fusion: combine rankings without score normalization."""
    n = len(scores_list[0])
    fused = np.zeros(n, dtype=float)
    for scores in scores_list:
        order = np.argsort(-scores, kind="stable")
        ranks = np.empty(n, dtype=int)
        ranks[order] = np.arange(1, n + 1)
        fused += 1.0 / (k + ranks)
    return fused


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("chunks", type=Path)
    parser.add_argument("query")
    parser.add_argument("-k", type=int, default=5)
    parser.add_argument(
        "--mode", choices=["bm25", "tfidf", "hybrid", "rrf"], default="hybrid"
    )
    args = parser.parse_args()

    chunks = load_chunks(args.chunks)
    if not chunks:
        print("No chunks found.")
        return

    texts = [chunk_text(c) for c in chunks]
    bm25 = BM25(texts)
    vectorizer = TfidfVectorizer(
        tokenizer=tokenize,
        lowercase=False,
        token_pattern=None,
        max_features=50000,
    )
    matrix = vectorizer.fit_transform(texts)

    bm25_scores = bm25.scores(args.query)
    query_vec = vectorizer.transform([args.query])
    tfidf_scores = cosine_similarity(query_vec, matrix).ravel()

    if args.mode == "bm25":
        scores = bm25_scores
    elif args.mode == "tfidf":
        scores = tfidf_scores
    elif args.mode == "rrf":
        scores = rrf([bm25_scores, tfidf_scores])
    else:
        scores = 0.5 * normalize(bm25_scores) + 0.5 * normalize(tfidf_scores)

    order = np.argsort(scores)[::-1][:args.k]
    print(f"query: {args.query}")
    print(f"mode: {args.mode} | chunks: {len(chunks)}")
    for rank, idx in enumerate(order, 1):
        chunk = chunks[idx]
        print(
            f"{rank}. score={scores[idx]:.4f}  "
            f"{chunk['file']}:{chunk['lineno']}-{chunk['end_lineno']}  "
            f"{chunk['qualname']}"
        )
        doc = chunk.get("docstring", "").strip().splitlines()
        if doc:
            print(f"   {doc[0][:120]}")


if __name__ == "__main__":
    main()
