#!/usr/bin/env python3
"""Print a snapshot of the project for weekly review and advisor updates.

Usage:
    python src/status.py
"""

import json
import re
import sys
from datetime import date
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent


def count_lines(path: Path) -> int:
    with path.open(encoding="utf-8") as f:
        return sum(1 for line in f if line.strip())


def main():
    print(f"# 项目状态快照\n\n日期：{date.today().isoformat()}\n")

    print("## 索引")
    index_dir = ROOT / "data" / "index"
    total = 0
    if index_dir.exists():
        for path in sorted(index_dir.glob("*_chunks.jsonl")):
            n = count_lines(path)
            total += n
            repo = path.stem.replace("_chunks", "")
            print(f"- {repo}: {n} 个函数级切块")
    print(f"- 合计：{total} 个切块\n")

    print("## 评测集")
    qa_path = ROOT / "data" / "eval" / "qa_seed.jsonl"
    if qa_path.exists():
        items = [json.loads(line) for line in qa_path.open(encoding="utf-8") if line.strip()]
        answerable = sum(1 for item in items if item.get("answerable"))
        repos = sorted({item["repo"] for item in items})
        types = sorted({item["type"] for item in items})
        print(f"- 种子集：{len(items)} 题（可答 {answerable}，无答案 {len(items) - answerable}）")
        print(f"- 仓库：{', '.join(repos)}")
        print(f"- 题型：{', '.join(types)}\n")
    else:
        print("- 种子集：未找到\n")

    print("## 首轮基线")
    report_path = ROOT / "data" / "eval" / "baseline_report.json"
    if report_path.exists():
        report = json.loads(report_path.read_text(encoding="utf-8"))
        print("| 方式 | Recall@5 | MRR@10 |")
        print("|---|---|---|")
        for mode, payload in report.get("modes", {}).items():
            overall = payload.get("overall", {})
            print(
                f"| {mode} | {overall.get('recall_at_5', 0):.3f} "
                f"| {overall.get('mrr_at_10', 0):.3f} |"
            )
        print()
    else:
        print("- 尚无基线报告\n")

    print("## 交付清单")
    checklist_path = ROOT / "交付清单.md"
    if checklist_path.exists():
        text = checklist_path.read_text(encoding="utf-8")
        done = len(re.findall(r"- \[x\]", text, re.IGNORECASE))
        todo = len(re.findall(r"- \[ \]", text))
        print(f"- 已完成 {done} 项，未完成 {todo} 项")
    else:
        print("- 未找到交付清单")

    print("\n## 工作日志")
    log_path = ROOT / "docs" / "工作日志.md"
    if log_path.exists():
        text = log_path.read_text(encoding="utf-8")
        days = re.findall(r"^## (\d{4}-\d{2}-\d{2})", text, re.MULTILINE)
        print(f"- 已记录 {len(days)} 天")
        if days:
            print(f"- 最近记录：{days[-1]}")
    else:
        print("- 未找到工作日志")

    print("\n> 下一步：把上面的数字摘 3–5 条，填进本周周报。")


if __name__ == "__main__":
    main()
