"""把金标扩到 15 条无答案，并切出 dev / test 两份，冻结后不再改。

    python tools/freeze_gold.py

规则：新增题目先确认语料里确实没有对应事项（脚本会打印关键词命中数），
      无答案题按事项名和正文都查一遍，避免把「其实有指南」的题标成无答案。
"""
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.core import db

GOLD = ROOT / "data" / "gold" / "queries.jsonl"
SPLIT = ROOT / "data" / "gold" / "split.json"

# 新增的三条无答案题（候选事项在市级库里查不到）
NEW = [
    ("q65", "无答案", "户口迁移怎么办", ["户口", "迁"]),
    ("q66", "无答案", "低保怎么申请", ["低保"]),
    ("q67", "无答案", "居住证怎么办", ["居住证"]),
]


def main():
    rows = [json.loads(line) for line in open(GOLD, encoding="utf-8") if line.strip()]
    have = {r["qid"] for r in rows}

    for qid, typ, query, kws in NEW:
        if qid in have:
            continue
        hits = []
        for kw in kws:
            n = db.query("SELECT COUNT(*) AS n FROM chunk WHERE text LIKE %s",
                         ("%" + kw + "%",), one=True)["n"]
            m = db.query("SELECT COUNT(*) AS n FROM item WHERE name LIKE %s",
                         ("%" + kw + "%",), one=True)["n"]
            hits.append("%s: 块%d/事项%d" % (kw, n, m))
        print("新增 %s %s（关键词命中 %s）" % (qid, query, "；".join(hits)))
        rows.append({"qid": qid, "type": typ, "query": query, "expect": []})

    with open(GOLD, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    answerable = [r["qid"] for r in rows if r["expect"]]
    no_answer = [r["qid"] for r in rows if not r["expect"]]
    # 每 3 条取 1 条进 test：可答与不可答各自均匀抽，保证两份比例一致
    test = answerable[::3] + no_answer[::3]
    dev = [q for q in answerable + no_answer if q not in test]
    split = {
        "frozen_at": "2026-11-29",
        "total": len(rows),
        "answerable": len(answerable),
        "no_answer": len(no_answer),
        "dev": dev,
        "test": test,
        "note": "test 冻结后不再调参；dev 用于调阈值与别名",
    }
    SPLIT.write_text(json.dumps(split, ensure_ascii=False, indent=1), encoding="utf-8")

    print("总题数 %d：可答 %d / 无答案 %d" % (len(rows), len(answerable), len(no_answer)))
    print("dev %d 条，test %d 条 -> %s" % (len(dev), len(test), SPLIT))
    print("类型分布：", Counter(r["type"] for r in rows).most_common())


if __name__ == "__main__":
    main()