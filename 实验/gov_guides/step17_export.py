"""把南和 776 个事项清单导出成 CSV，并按高频领域筛候选。"""
import csv
import re

from docx import Document

SRC = r"E:\毕业设计\data\gov_guides\nanhe\file\1780988178429402be5829e8636a3253019eab2aeffd6cf4.docx"
OUT_ALL = r"E:\毕业设计\data\gov_guides\nanhe\事项清单_776.csv"
OUT_PICK = r"E:\毕业设计\data\gov_guides\nanhe\高频候选_30.csv"

d = Document(SRC)
t = d.tables[0]
rows = []
for r in t.rows[1:]:
    cells = [c.text.strip().replace("\n", " ") for c in r.cells]
    if len(cells) >= 7 and cells[2] and re.search(r"[\u4e00-\u9fa5]", cells[2]):
        rows.append(
            {
                "序号": cells[0],
                "事项名称": cells[2],
                "事项类型": cells[3],
                "行使层级": cells[4],
                "实施机关": cells[5],
                "设定依据": cells[7] if len(cells) > 7 else "",
            }
        )

with open(OUT_ALL, "w", encoding="utf-8-sig", newline="") as fp:
    w = csv.DictWriter(fp, fieldnames=list(rows[0].keys()))
    w.writeheader()
    w.writerows(rows)
print("全部事项:", len(rows))

# 高频领域关键词
DOMAINS = {
    "社保": r"社会保险|养老保险|失业保险|工伤|参保|社保|退休|缴费",
    "医保": r"医疗保险|医保|医疗救助|生育保险|异地就医",
    "公积金": r"住房公积金|公积金",
    "户政": r"户口|户籍|居民身份证|居住证|出入境|护照|港澳|台湾|边境",
    "营业执照": r"营业执照|市场主体登记|企业登记|个体工商户",
}

picked = []
for dom, pat in DOMAINS.items():
    hit = [r for r in rows if re.search(pat, r["事项名称"])]
    print(f"{dom}: {len(hit)} 个")
    picked.extend([dict(r, 领域=dom) for r in hit[:8]])

with open(OUT_PICK, "w", encoding="utf-8-sig", newline="") as fp:
    w = csv.DictWriter(fp, fieldnames=["领域"] + list(rows[0].keys()))
    w.writeheader()
    w.writerows(picked)
print("候选:", len(picked), "->", OUT_PICK)
for r in picked[:40]:
    print(f"  [{r['领域']}] {r['事项名称'][:36]} | {r['事项类型']} | {r['实施机关'][:16]}")