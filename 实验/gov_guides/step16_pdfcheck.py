"""对下载的 PDF 附件做个体检：能不能抽文、是不是指南、字段全不全。"""
import json
import os
import re
import sys

ROOT = r"E:\毕业设计"
sys.path.insert(0, os.path.join(ROOT, "_converted", "pylibs"))
from pypdf import PdfReader

MP = os.path.join(ROOT, "data", "gov_guides", "nanhe", "manifest.jsonl")
rows = [json.loads(l) for l in open(MP, encoding="utf-8")]

FIELDS = {
    "name": r"事项名称",
    "cond": r"受理条件|办理条件",
    "mats": r"申请材料|申报材料|所需材料",
    "time": r"办结时限|办理时限|承诺时限",
    "org": r"经办单位|实施主体|实施机关",
    "tel": r"联系电话|咨询电话",
    "addr": r"办公地址|办理地点",
}

stats = {"pdf": 0, "ok_text": 0, "guide": 0, "field_full": 0}
examples = []
for r in rows:
    for att in r["attachments"]:
        p = att.get("path")
        if not p or not p.lower().endswith(".pdf"):
            continue
        full = os.path.join(ROOT, p)
        if not os.path.exists(full):
            continue
        stats["pdf"] += 1
        try:
            txt = "\n".join((pg.extract_text() or "") for pg in PdfReader(full).pages)
        except Exception:
            continue
        if len(txt) < 100:
            continue
        stats["ok_text"] += 1
        hit = {k: bool(re.search(v, txt)) for k, v in FIELDS.items()}
        n = sum(hit.values())
        if hit["cond"] or hit["mats"]:
            stats["guide"] += 1
        if n >= 5:
            stats["field_full"] += 1
            examples.append((n, r["title"][:40], os.path.basename(full)))

print(stats)
print("字段>=5 的 PDF 指南：")
for n, t, f in examples:
    print(f"  {n} | {t} | {f}")