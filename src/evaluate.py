#!/usr/bin/env python3
"""Offline retrieval evaluation: Recall@k and MRR.

Usage:
    python src/evaluate.py --qa data/eval/qa_seed.jsonl --k 10
    python src/evaluate.py --qa data/eval/qa_seed.jsonl --k 10 --repo click
"""

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

sys.path.insert(0, str(Path(__file__).parent))
from retrieve import BM25, chunk_text, load_chunks, normalize, rrf, tokenize

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


class RepoIndex:
    def __init__(self, chunks):
        self.chunks = chunks
        self.texts = [chunk_text(c) for c in chunks]
        self.bm25 = BM25(self.texts)
        self.vectorizer = TfidfVectorizer(
            tokenizer=tokenize,
            lowercase=False,
            token_pattern=None,
            max_features=50000,
        )
        self.matrix = self.vectorizer.fit_transform(self.texts)

    def rank(self, query, mode, k):
        bm25_scores = self.bm25.scores(query)
        tfidf_scores = cosine_similarity(
            self.vectorizer.transform([query]), self.matrix
        ).ravel()
        if mode == "bm25":
            scores = bm25_scores
        elif mode == "tfidf":
            scores = tfidf_scores
        elif mode == "rrf":
            scores = rrf([bm25_scores, tfidf_scores])
        else:
            scores = 0.5 * normalize(bm25_scores) + 0.5 * normalize(tfidf_scores)
        order = np.argsort(-scores, kind="stable")[:k]
        return [(int(i), float(scores[i])) for i in order]

    def is_gold(self, idx, gold):
        chunk = self.chunks[idx]
        return chunk["file"] == gold["file"] and chunk["qualname"] == gold["qualname"]


def load_qa(path, repo=None):
    items = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            qa = json.loads(line)
            if repo and qa["repo"] != repo:
                continue
            items.append(qa)
    return items


def first_gold_rank(index, ranked, gold):
    for rank, (idx, _score) in enumerate(ranked, 1):
        if index.is_gold(idx, gold):
            return rank
    return None


def summarize(rows):
    answerable = [r for r in rows if r["answerable"]]
    n = len(answerable)
    if n == 0:
        return {"n": 0}
    hits1 = sum(1 for r in answerable if r["rank"] and r["rank"] <= 1)
    hits5 = sum(1 for r in answerable if r["rank"] and r["rank"] <= 5)
    mrr = sum(1.0 / r["rank"] for r in answerable if r["rank"]) / n
    return {
        "n": n,
        "recall_at_1": hits1 / n,
        "recall_at_5": hits5 / n,
        "mrr_at_10": mrr,
    }


def fmt(value):
    return f"{value:.3f}"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--index-dir", type=Path, default=Path("data/index"))
    parser.add_argument("--qa", type=Path, default=Path("data/eval/qa_seed.jsonl"))
    parser.add_argument("-k", "--k", type=int, default=10)
    parser.add_argument("--modes", default="bm25,tfidf,hybrid")
    parser.add_argument("--repo", default=None, help="Only evaluate one repo")
    parser.add_argument("-o", "--output", type=Path, default=Path("data/eval/baseline_report.json"))
    args = parser.parse_args()

    qa_items = load_qa(args.qa, args.repo)
    if not qa_items:
        print("No questions loaded.")
        return

    repos = sorted({qa["repo"] for qa in qa_items})
    indexes = {}
    for repo in repos:
        index_path = args.index_dir / f"{repo}_chunks.jsonl"
        indexes[repo] = RepoIndex(load_chunks(index_path))
        print(f"loaded {repo}: {len(indexes[repo].chunks)} chunks")

    modes = [m.strip() for m in args.modes.split(",") if m.strip()]
    report = {"qa_file": str(args.qa), "k": args.k, "modes": {}}

    for mode in modes:
        rows = []
        for qa in qa_items:
            if not qa["answerable"]:
                continue
            index = indexes[qa["repo"]]
            ranked = index.rank(qa["question"], mode, args.k)
            rank = first_gold_rank(index, ranked, qa["gold"])
            rows.append({
                "id": qa["id"],
                "repo": qa["repo"],
                "type": qa["type"],
                "question": qa["question"],
                "answerable": True,
                "rank": rank,
                "top5": [
                    f"{index.chunks[i]['file']}:{index.chunks[i]['lineno']} "
                    f"{index.chunks[i]['qualname']}"
                    for i, _ in ranked[:5]
                ],
            })
        overall = summarize(rows)
        report["modes"][mode] = {"overall": overall, "questions": rows}

        print(f"\n== mode: {mode} (n={overall['n']}) ==")
        print(f"Recall@1 = {fmt(overall['recall_at_1'])}  "
              f"Recall@5 = {fmt(overall['recall_at_5'])}  "
              f"MRR@10 = {fmt(overall['mrr_at_10'])}")

        by_repo = defaultdict(list)
        by_type = defaultdict(list)
        for r in rows:
            by_repo[r["repo"]].append(r)
            by_type[r["type"]].append(r)

        print("  by repo:")
        for repo in sorted(by_repo):
            s = summarize(by_repo[repo])
            print(f"    {repo:9s} n={s['n']:2d}  R@1={fmt(s['recall_at_1'])}  "
                  f"R@5={fmt(s['recall_at_5'])}  MRR={fmt(s['mrr_at_10'])}")

        print("  by type:")
        for qtype in sorted(by_type):
            s = summarize(by_type[qtype])
            print(f"    {qtype:17s} n={s['n']:2d}  R@1={fmt(s['recall_at_1'])}  "
                  f"R@5={fmt(s['recall_at_5'])}  MRR={fmt(s['mrr_at_10'])}")

    print("\n== misses (hybrid) ==")
    hybrid_rows = report["modes"].get("hybrid", {}).get("questions", [])
    for r in hybrid_rows:
        if not r["rank"]:
            print(f"  {r['id']}: {r['question']}")
            print(f"    gold not in top-{args.k}")
            for i, item in enumerate(r["top5"], 1):
                print(f"    {i}. {item}")
    if not any(not r["rank"] for r in hybrid_rows):
        print("  none")

    answerable_n = sum(1 for q in qa_items if q["answerable"])
    report["unanswerable_n"] = len(qa_items) - answerable_n
    print(f"\nunanswerable questions: {report['unanswerable_n']} (abstention not scored yet)")

    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    print(f"report saved to {args.output}")


if __name__ == "__main__":
    main()
