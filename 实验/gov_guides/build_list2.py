"""从「有 ywcode、能打开指南页」的事项里，按民生相关性挑 60 个。"""
import json
import re
from collections import Counter

ROWS = r"E:\毕业设计\data\gov_guides\jiangsu_suzhou.jsonl"
OUT = r"E:\毕业设计\data\gov_guides\jiangsu_suzhou\selection.jsonl"

rows = [json.loads(l) for l in open(ROWS, encoding="utf-8")]
pool = [r for r in rows if r.get("ywcode")]

NOISE = re.compile(r"处罚|奖励|检查|咨询|公证|撤销|调查|收费|价格|成本|结算|定点|"
                   r"年检|复核|抽查|投诉|诉讼|复议|信用|广告|审查|核准（")

GOOD = re.compile(r"申领|支付|登记|认定|审批|核发|办理|开户|转移接续|提取|贷款|备案")
CORE = re.compile(r"养老|退休|工伤|失业|医疗|生育|护理|公积金|户口|落户|居住证|护照|"
                  r"港澳|台湾|出入境|残疾|救助|殡葬|慈善|教师|学费|入学|个体|企业登记|公司登记|食品")

scored = []
for r in pool:
    name = r["task_name"] or ""
    if NOISE.search(name):
        continue
    s = 0
    if CORE.search(name):
        s += 5
    if GOOD.search(name):
        s += 2
    if r.get("dept_name") and re.search(r"人力资源和社会保障|医疗保障|公积金|公安|民政|教育|市场监督|卫生健康|残疾人", r["dept_name"]):
        s += 2
    if s >= 5:
        scored.append((s, len(name), r))

scored.sort(key=lambda x: (-x[0], x[1]))
picked, seen = [], set()
for s, _, r in scored:
    if r["task_code"] in seen:
        continue
    if (r["task_name"], r.get("dept_name")) in seen:
        continue
    seen.add(r["task_code"])
    picked.append(r)
    if len(picked) >= 60:
        break

print("可抓指南池:", len(pool), "| 选中:", len(picked))
print("部门:", dict(Counter((r.get("dept_name") or "?")[:12] for r in picked).most_common(8)))
for i, r in enumerate(picked, 1):
    print(f"{i:2d}. {r['task_name'][:32]} | {(r.get('dept_name') or '')[:14]}")

with open(OUT, "w", encoding="utf-8") as fp:
    for r in picked:
        fp.write(json.dumps(r, ensure_ascii=False) + "\n")