"""解析「政务服务事项清单」docx，数事项。"""
import re
import sys

from docx import Document

p = r"E:\毕业设计\data\gov_guides\nanhe\file\1780988178429402be5829e8636a3253019eab2aeffd6cf4.docx"
d = Document(p)
print("tables", len(d.tables), "paras", len(d.paragraphs))
for ti, t in enumerate(d.tables[:3]):
    print(f"--- table{ti} rows={len(t.rows)} cols={len(t.columns)}")
    for r in t.rows[:5]:
        print("   ", " | ".join(c.text.strip().replace("\n", " ")[:22] for c in r.cells))

if d.tables:
    t = d.tables[0]
    names = []
    hdr = [c.text.strip() for c in t.rows[0].cells]
    print("header:", hdr)
    idx = None
    for i, h in enumerate(hdr):
        if "事项名称" in h or h in ("事项", "名称"):
            idx = i
    print("name col:", idx)
    if idx is not None:
        for r in t.rows[1:]:
            cells = [c.text.strip() for c in r.cells]
            if idx < len(cells) and cells[idx] and re.search(r"[\u4e00-\u9fa5]", cells[idx]):
                names.append(cells[idx])
    print("事项数:", len(names), "去重:", len(set(names)))
    print("样例:", names[:10])