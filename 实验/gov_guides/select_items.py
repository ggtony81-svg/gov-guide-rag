"""按「高频个人事项」重新筛 80 个，而不是按部门顺序截取。"""
import json
import re
from collections import OrderedDict

SRC = r"E:\毕业设计\data\gov_guides\jiangsu_suzhou.jsonl"
rows = [json.loads(l) for l in open(SRC, encoding="utf-8")]

CATS = OrderedDict([
    ("社保", r"养老保险|退休|工伤|失业|社会保险|参保|缴费|社保卡|转移接续|待遇|供养"),
    ("医保", r"医疗保险|生育津贴|生育医疗|异地就医|护理保险|医疗费用|门诊|医保"),
    ("公积金", r"住房公积金|公积金"),
    ("户政", r"户口|户籍|身份证|居住证|落户|迁移|暂住"),
    ("出入境", r"护照|港澳|台湾|出入境|签注|居留|通行证"),
    ("民政", r"结婚|离婚|婚姻登记|低保|救助|残疾|殡葬|收养|特困|临时救助"),
    ("市场监管", r"企业登记|营业执照|个体工商户|食品经营许可|药品经营许可|名称登记"),
    ("教育", r"学籍|入学|教师资格|学费补偿|助学"),
])

BUDGET = {"社保": 18, "医保": 12, "公积金": 10, "户政": 12,
          "出入境": 10, "民政": 12, "市场监管": 10, "教育": 6}

# 噪音：公证、纯咨询查询、奖励处罚、定点机构结算、社会组织章程类
EXCLUDE = re.compile(r"公证|咨询|查询|奖励|处罚|检查|定点|结算|收费|价格|成本|调查|"
                     r"古建筑|船舶文书|捐赠|联网认证|信息确认|修改章程|变更|补发|挂失|"
                     r"注销|备案|评定|认定（涉军）|复核")

picked, seen = [], set()
stats = {}
for cat, pat in CATS.items():
    cands = [r for r in rows if re.search(pat, r["task_name"] or "")
             and not EXCLUDE.search(r["task_name"] or "")]
    # 排序：先公共服务/行政许可，再名字短的（通常更基础），排除"奖励/处罚/检查"
    def rank(r):
        t = r.get("task_name") or ""
        bad = 1 if re.search(r"奖励|处罚|检查|复议|诉讼|赔偿", t) else 0
        return (bad, 0 if re.search(r"许可|公共服务|给付|确认|登记", t) else 1, len(t))
    cands.sort(key=rank)
    n = 0
    for r in cands:
        if n >= BUDGET[cat]:
            break
        if r["task_code"] in seen:
            continue
        seen.add(r["task_code"])
        picked.append(dict(r, cat=cat))
        n += 1
    stats[cat] = n

print("选取:", len(picked))
for c, n in stats.items():
    print(f"  {c}: {n}")
print("\n清单:")
for i, r in enumerate(picked, 1):
    print(f"{i:2d}. [{r['cat']}] {r['task_name'][:30]} | {(r['dept_name'] or '')[:14]}")

with open(r"E:\毕业设计\data\gov_guides\jiangsu_suzhou\selection.jsonl", "w", encoding="utf-8") as fp:
    for r in picked:
        fp.write(json.dumps(r, ensure_ascii=False) + "\n")