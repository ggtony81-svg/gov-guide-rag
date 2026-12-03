"""实测 B 组（结构化切块）的证据字段覆盖率，用来和 A 组对照。

只测「top1 事项的证据里能不能找到办理地点 / 承诺时限 / 申请材料」，
不重复跑指标（指标见 tools/selftest_rag.py）。
"""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.core import config
from app.rag.retriever import build_evidence, get_retriever

FIELD_MARKS = {"办理地点": "办理地点：", "办理时限": "承诺办结时限：", "申请材料": "申请材料"}


def main():
    t0 = time.time()
    r = get_retriever()
    gold = [json.loads(line) for line in open(config.GOLD, encoding="utf-8") if line.strip()]
    answerable = [g for g in gold if g["expect"]]

    cov = {k: 0 for k in FIELD_MARKS}
    for g in answerable:
        cands, _ = r.search(g["query"], top_k=5)
        evidence = build_evidence(r, cands, n=4)
        joined = "\n".join(e["text"] for e in evidence)
        for k, mark in FIELD_MARKS.items():
            cov[k] += int(mark in joined)

    n = len(answerable)
    result = {k: round(v / n, 3) for k, v in cov.items()}
    print("B 组字段覆盖率（%d 条可答题）：%s" % (n, result))

    out = config.DATA / "eval" / "ablation_A.json"
    data = json.loads(out.read_text(encoding="utf-8"))
    data["baseline_B"]["field_coverage"] = result
    data["baseline_B"]["field_coverage_measured_at"] = time.strftime("%Y-%m-%d")
    out.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    print("已写回 %s（%.1fs）" % (out, time.time() - t0))


if __name__ == "__main__":
    main()