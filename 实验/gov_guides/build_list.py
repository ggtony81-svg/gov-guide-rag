"""按「用户真会问的事项」白名单，在 1422 个苏州事项里挑，取详情。"""
import json
import re
from collections import OrderedDict

ROWS = r"E:\毕业设计\data\gov_guides\jiangsu_suzhou.jsonl"
OUT = r"E:\毕业设计\data\gov_guides\jiangsu_suzhou\selection.jsonl"

rows = [json.loads(l) for l in open(ROWS, encoding="utf-8")]
NOISE = re.compile(r"处罚|奖励|检查|咨询|公证|备案|变更|注销|补发|挂失|撤销|调查|"
                   r"收费|价格|成本|结算|定点|年检|复核|抽查|投诉")

WHITE = OrderedDict([
    ("社保", [
        r"^失业登记$", r"失业保险金申领", r"灵活就业人员.*社会保险登记",
        r"^城乡居民参保登记$", r"^职工参保登记$", r"养老保险关系.*转移接续",
        r"企业职工基本养老保险退休审批", r"^工伤认定", r"^工伤康复", r"社会保障卡",
    ]),
    ("医保", [
        r"^生育津贴支付$", r"^生育医疗费支付$", r"^门诊费用报销$", r"异地就医",
        r"长期护理保险失能等级评估", r"个人账户.*一次性支取", r"门诊慢特病",
    ]),
    ("公积金", [
        r"购买.*提取住房公积金|购买自住住房提取", r"租赁自住住房提取", r"住房公积金贷款|购买、建造、翻建、大修",
        r"提前还清", r"缴存使用证明", r"还清证明", r"单位登记开户",
    ]),
    ("户政出入境", [
        r"毕业生落户", r"人才落户", r"居住证", r"普通护照签发", r"往来港澳通行证",
        r"往来港澳签注", r"往来台湾通行证", r"前往台湾签注", r"前往港澳通行证", r"出入境记录",
    ]),
    ("民政", [
        r"结婚登记|婚姻登记", r"离婚登记", r"最低生活保障|低保", r"临时救助", r"特困",
        r"残疾人证", r"受灾人员救助", r"殡葬", r"慈善组织认定",
    ]),
    ("市场监管", [
        r"个体工商户.*登记", r"合伙企业登记", r"公司登记|有限责任公司", r"食品经营许可", r"药品经营许可",
    ]),
    ("教育", [
        r"教师资格认定", r"义务教育.*入学|入学一件事", r"学费补偿",
    ]),
    ("其他高频", [
        r"企业职工基本养老保险待遇审核", r"统筹地区以外交通、食宿费申领",
        r"苏州市男职工一次性生育补贴申领", r"护理机构申请长期护理保险定点协议管理",
        r"医疗救助对象手工", r"建设殡仪馆、火葬场", r"建设殡仪服务站、骨灰堂",
        r"慈善组织公开募捐资格", r"中等职业学校教师资格认定", r"中等职业学校实习指导教师资格认定",
        r"第二类医疗器械经营首次备案", r"国产普通化妆品备案", r"医疗器械网络销售备案",
        r"保安员证核发", r"网络安全等级保护备案", r"补领、换领机动车登记证书",
    ]),
])

picked, used, missed = [], set(), []
for cat, pats in WHITE.items():
    for pat in pats:
        cands = [r for r in rows if re.search(pat, r["task_name"] or "") and not NOISE.search(r["task_name"] or "")]
        if not cands:
            missed.append((cat, pat))
            continue
        def rank(r):
            t = r["task_name"]
            return (0 if re.search(r"许可|公共服务|给付|确认|登记", t) else 1, len(t))
        cands.sort(key=rank)
        r = cands[0]
        if r["task_code"] in used:
            continue
        used.add(r["task_code"])
        picked.append(dict(r, cat=cat))

print(f"白名单命中 {len(picked)} 个，未命中 {len(missed)} 条")
from collections import Counter
print("分类:", dict(Counter(p["cat"] for p in picked)))
print("\n未命中（苏州市级库没有）:")
for cat, pat in missed:
    print(f"  [{cat}] {pat}")

print("\n清单:")
for i, r in enumerate(picked, 1):
    print(f"{i:2d}. [{r['cat']}] {r['task_name'][:34]}")

with open(OUT, "w", encoding="utf-8") as fp:
    for r in picked:
        fp.write(json.dumps(r, ensure_ascii=False) + "\n")