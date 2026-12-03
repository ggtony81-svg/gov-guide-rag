"""统计已采集的办事指南：事项数、字段覆盖、来源分布。"""
import json
import os
import re
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
OUT = os.path.join(ROOT, "data", "gov_guides")
sys.path.insert(0, os.path.join(ROOT, "_converted", "pylibs"))

FIELDS = {
    "事项名称": r"事项名称",
    "受理条件": r"受理条件|办理条件",
    "申请材料": r"申请材料|申报材料|所需材料",
    "办结时限": r"办结时限|办理时限|承诺时限",
    "经办单位": r"经办单位|实施主体|责任部门",
    "联系电话": r"联系电话|咨询电话|电话",
    "办理地点": r"办公地址|办理地点|地址",
    "服务渠道": r"服务渠道|办理渠道|网上办理",
}


def pdf_text(path):
    try:
        from pypdf import PdfReader
    except Exception:
        return ""
    try:
        r = PdfReader(path)
        return "\n".join((p.extract_text() or "") for p in r.pages)
    except Exception:
        return ""


def clean_name(title, text, district):
    """从标题或正文抽事项名称。"""
    # PDF/正文里常写「事项名称 xxx」
    m = re.search(r"事项名称[：: ]\s*([^\s，。；]{2,40})", text)
    if m:
        return m.group(1)
    t = re.sub(r"^[^ ]{2,20}(区|县|市)?[^\s]{0,10}(局|委|办)\s+", "", title or "")
    t = re.sub(r"[（(]?(办事指南|服务指南|办理指南|业务流程和办理规范)[）)]?$", "", t)
    t = re.sub(r"^.{2,6}(区|县|市)", "", t) if district and district[:2] in t else t
    return t.strip(" -_")


def main(district=None):
    dirs = [district] if district else [d for d in os.listdir(OUT) if os.path.isdir(os.path.join(OUT, d))]
    rows = []
    for d in dirs:
        mp = os.path.join(OUT, d, "manifest.jsonl")
        if not os.path.exists(mp):
            continue
        for line in open(mp, encoding="utf-8"):
            rec = json.loads(line)
            txt = rec.get("text", "")
            for att in rec.get("attachments", []):
                p = att.get("path")
                if p:
                    full = os.path.join(ROOT, p)
                    if os.path.exists(full):
                        txt += "\n" + pdf_text(full)
            rec["fulltext"] = txt
            rec["name"] = clean_name(rec.get("title", ""), txt, rec.get("district", ""))
            rec["fields"] = {k: bool(re.search(v, txt)) for k, v in FIELDS.items()}
            rows.append(rec)

    print(f"文章数 {len(rows)}")
    names = {}
    for r in rows:
        key = re.sub(r"[\s“”\"'（）()、，,。.]", "", r["name"])
        names.setdefault(key, []).append(r)
    print(f"去重后事项数 {len(names)}")
    full = [k for k, v in names.items() if sum(1 for r in v if sum(r["fields"].values()) >= 4)]
    print(f"字段>=4 的事项数 {len(full)}")

    cnt = {k: sum(1 for r in rows if r["fields"][k]) for k in FIELDS}
    print("字段覆盖（按文章计）:")
    for k, v in cnt.items():
        print(f"  {k}: {v}")

    print("\n事项清单:")
    for k, v in sorted(names.items()):
        r = v[0]
        print(f"  {r['name'][:40]:40s} {r['district']} {r.get('published', '')} 字段{sum(r['fields'].values())}/8")

    with open(os.path.join(OUT, "summary.json"), "w", encoding="utf-8") as fp:
        json.dump(
            {
                "articles": len(rows),
                "items": len(names),
                "field_counts": cnt,
                "items_list": [
                    {"name": v[0]["name"], "url": v[0]["url"], "published": v[0].get("published"),
                     "fields": v[0]["fields"]} for k, v in names.items()
                ],
            },
            fp,
            ensure_ascii=False,
            indent=1,
        )


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else None)