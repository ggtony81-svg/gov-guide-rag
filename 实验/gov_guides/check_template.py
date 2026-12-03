"""校验人工抄录的《事项指南》表：缺哪些字段、有没有重复、来源 URL 是否成形。

用法：
    python check_template.py data/gov_guides/模板_事项指南.csv
"""
import csv
import re
import sys

REQUIRED = ["事项名称", "受理条件", "申请材料", "承诺时限", "办理地点", "咨询电话", "来源URL", "抓取日期"]


def check(path):
    rows = list(csv.DictReader(open(path, encoding="utf-8-sig")))
    print(f"共 {len(rows)} 行")
    seen = {}
    for i, r in enumerate(rows, start=2):
        missing = [k for k in REQUIRED if not (r.get(k) or "").strip()]
        urls = re.findall(r"https?://\S+", r.get("来源URL") or "")
        if not urls:
            missing.append("来源URL(无有效链接)")
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", (r.get("抓取日期") or "").strip()):
            missing.append("抓取日期(格式应为 YYYY-MM-DD)")
        name = (r.get("事项名称") or "").strip()
        if name in seen:
            missing.append(f"重复(第{seen[name]}行)")
        seen.setdefault(name, i)
        if missing:
            print(f"  第{i}行 {name or '(空)'} -> 缺 {'、'.join(missing)}")
        else:
            print(f"  第{i}行 {name} OK")
    filled = sum(1 for r in rows if all((r.get(k) or "").strip() for k in REQUIRED))
    print(f"完整行 {filled}/{len(rows)}")


if __name__ == "__main__":
    check(sys.argv[1] if len(sys.argv) > 1 else r"data/gov_guides/模板_事项指南.csv")