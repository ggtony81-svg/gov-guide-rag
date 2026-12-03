"""挑出字段较全的指南文章，给人看。"""
import json
import re

MP = r"E:\毕业设计\data\gov_guides\nanhe\manifest.jsonl"
rows = [json.loads(l) for l in open(MP, encoding="utf-8")]

FIELDS = {
    "名称": r"事项名称",
    "条件": r"受理条件|办理条件",
    "材料": r"申请材料|申报材料|所需材料",
    "时限": r"办结时限|办理时限|承诺时限",
    "单位": r"经办单位|实施主体|责任部门|实施机关",
    "电话": r"联系电话|咨询电话|电话",
    "地址": r"办公地址|办理地点|地址",
    "渠道": r"服务渠道|办理渠道|网上办理",
}

scored = []
for r in rows:
    t = r["text"]
    n = sum(1 for v in FIELDS.values() if re.search(v, t))
    scored.append((n, r["title"][:44], r["published"], len(r["attachments"]), r["url"]))

scored.sort(reverse=True)
print("字段数 | 标题 | 发布 | 附件 | URL")
for n, title, pub, att, url in scored:
    if n >= 4:
        print(f"{n} | {title} | {pub} | {att} | {url}")

print()
print("按类型粗分：")
kinds = {"指南": 0, "清单": 0, "其他": 0}
for r in rows:
    t = r["title"]
    if "指南" in t and "执法" not in t:
        kinds["指南"] += 1
    elif "清单" in t:
        kinds["清单"] += 1
    else:
        kinds["其他"] += 1
print(kinds)