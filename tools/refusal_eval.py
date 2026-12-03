"""拒答指标：判定层在「可答 / 不可答」两组上的表现。

    python tools/refusal_eval.py

口径：判定层说 can_answer=false 就是拒答。
  - 正确拒答率：15 条无答案题里被正确拒掉的比例
  - 误拒率：52 条可答题里被误拒的比例
  - 漏拒率：15 条无答案题里被判成可答的比例
只测判定层，不跑生成层（生成层的拒答另有 grounded 标记，写在工具输出里说明）。
"""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.core import config
from app.rag import judge
from app.rag.retriever import get_retriever, uniq_items


def candidates(cands, n=3):
    out, seen = [], set()
    for c in cands:
        if c.item in seen:
            continue
        seen.add(c.item)
        out.append({"item": c.item, "text": c.text})
        if len(out) >= n:
            break
    return out


def main():
    t0 = time.time()
    r = get_retriever()
    gold = [json.loads(line) for line in open(config.GOLD, encoding="utf-8") if line.strip()]
    answerable = [g for g in gold if g["expect"]]
    no_answer = [g for g in gold if not g["expect"]]

    def run(group):
        rows = []
        for g in group:
            cands, _ = r.search(g["query"], top_k=5)
            j = judge.judge(g["query"], candidates(cands))
            rows.append({
                "qid": g["qid"], "query": g["query"],
                "can_answer": j["can_answer"],
                "reason": j.get("reason", ""),
                "top1": uniq_items(cands, 1)[0] if cands else "",
                "cached": j.get("cached", False),
            })
            print("  %-4s %-14s can_answer=%-5s %s"
                  % (g["qid"], g["query"][:12], j["can_answer"], (j.get("reason") or "")[:30]))
        return rows

    print("== 可答题（%d）==" % len(answerable))
    ans_rows = run(answerable)
    print("== 无答案题（%d）==" % len(no_answer))
    no_rows = run(no_answer)

    false_reject = [x for x in ans_rows if not x["can_answer"]]
    correct_reject = [x for x in no_rows if not x["can_answer"]]
    miss_reject = [x for x in no_rows if x["can_answer"]]

    n_a, n_n = len(ans_rows), len(no_rows)
    result = {
        "judge_model": "deepseek-chat（judge v2）",
        "answerable": n_a,
        "no_answer": n_n,
        "correct_reject": len(correct_reject),
        "correct_reject_rate": round(len(correct_reject) / n_n, 3),
        "false_reject": len(false_reject),
        "false_reject_rate": round(len(false_reject) / n_a, 3),
        "miss_reject": len(miss_reject),
        "miss_reject_rate": round(len(miss_reject) / n_n, 3),
        "false_reject_cases": [{"qid": x["qid"], "query": x["query"], "reason": x["reason"]}
                               for x in false_reject],
        "miss_reject_cases": [{"qid": x["qid"], "query": x["query"],
                               "top1": x["top1"], "reason": x["reason"]}
                              for x in miss_reject],
        "elapsed_s": round(time.time() - t0, 1),
    }
    out = config.DATA / "eval" / "refusal.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")

    print("\n正确拒答 %d/%d = %.1f%%" % (len(correct_reject), n_n, 100 * len(correct_reject) / n_n))
    print("误拒 %d/%d = %.1f%%" % (len(false_reject), n_a, 100 * len(false_reject) / n_a))
    print("漏拒 %d/%d = %.1f%%" % (len(miss_reject), n_n, 100 * len(miss_reject) / n_n))
    print("结果写入 %s（%.0fs）" % (out, time.time() - t0))


if __name__ == "__main__":
    main()