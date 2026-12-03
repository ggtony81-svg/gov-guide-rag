"""把 80 份指南切成检索用的 chunk（事项—条件—材料—环节—依据）。"""
import json
import os
import re

SRC = r"E:\毕业设计\data\gov_guides\jiangsu_suzhou\guides.jsonl"
OUT_DIR = r"E:\毕业设计\data\processed"
OUT = os.path.join(OUT_DIR, "chunks.jsonl")
os.makedirs(OUT_DIR, exist_ok=True)

recs = [json.loads(l) for l in open(SRC, encoding="utf-8")]


def base(r):
    return {
        "city": "苏州",
        "dept": r.get("实施主体", ""),
        "type": r.get("事项类型", ""),
        "url": r.get("url", ""),
        "fetch_date": r.get("fetch_date", ""),
    }


chunks = []
for r in recs:
    name = r.get("事项名称", "")
    b = base(r)

    # 1) 概览：把身份类和时限类信息放一起，方便"办多久""去哪办"这类问法
    overview = []
    if r.get("事项类型"):
        overview.append(f"事项类型：{r['事项类型']}")
    if r.get("行使层级"):
        overview.append(f"行使层级：{r['行使层级']}")
    if r.get("办理形式"):
        overview.append(f"办理形式：{r['办理形式']}")
    if r.get("到现场次数"):
        overview.append(f"到办事现场次数：{r['到现场次数']}")
    if r.get("服务对象"):
        overview.append(f"服务对象：{r['服务对象']}")
    if r.get("法定办结时限"):
        overview.append(f"法定办结时限：{r['法定办结时限']}个工作日")
    if r.get("承诺办结时限"):
        overview.append(f"承诺办结时限：{r['承诺办结时限']}个工作日")
    if r.get("办理地点"):
        overview.append(f"办理地点：{r['办理地点']}")
    if r.get("办理时间"):
        overview.append(f"办理时间：{r['办理时间']}")
    if r.get("咨询方式"):
        overview.append(f"咨询电话：{r['咨询方式']}")
    if overview:
        chunks.append(dict(b, id=f"{r['task_code']}-overview", item=name, kind="概览",
                           text=f"【{name}】实施主体：{r.get('实施主体','')}。" + "；".join(overview) + "。"))

    # 2) 受理条件
    if r.get("受理条件"):
        chunks.append(dict(b, id=f"{r['task_code']}-cond", item=name, kind="受理条件",
                           text=f"【{name}】受理条件：{r['受理条件']}"))

    # 3) 材料：一条材料一个 chunk 太碎，整体一个 chunk，保留结构
    mats = r.get("申请材料") or []
    if mats:
        lines = []
        for i, m in enumerate(mats, 1):
            seg = f"{i}. {m.get('材料名称','')}"
            if m.get("来源渠道"):
                seg += f"（来源：{m['来源渠道']}"
                if m.get("份数"):
                    seg += f"，{m['份数']}份"
                seg += "）"
            if m.get("必要性"):
                seg += f"，{m['必要性']}"
            lines.append(seg)
        chunks.append(dict(b, id=f"{r['task_code']}-mats", item=name, kind="申请材料",
                           text=f"【{name}】申请材料共{len(mats)}项：" + "；".join(lines) + "。"))

    # 4) 流程：一个环节一个 chunk，问"第几步"能命中
    flow = r.get("办理流程") or []
    if flow:
        seq = "→".join(f"{f.get('环节','')}({f.get('时限(工作日)','')}个工作日)" for f in flow)
        chunks.append(dict(b, id=f"{r['task_code']}-flow", item=name, kind="办理流程",
                           text=f"【{name}】办理流程共{len(flow)}个环节：{seq}。"))

    # 5) 设定依据
    if r.get("设定依据"):
        chunks.append(dict(b, id=f"{r['task_code']}-law", item=name, kind="设定依据",
                           text=f"【{name}】设定依据：{r['设定依据'][:600]}"))

with open(OUT, "w", encoding="utf-8") as fp:
    for c in chunks:
        fp.write(json.dumps(c, ensure_ascii=False) + "\n")

kinds = {}
for c in chunks:
    kinds[c["kind"]] = kinds.get(c["kind"], 0) + 1
lens = [len(c["text"]) for c in chunks]
print("事项数", len(recs), "chunk 数", len(chunks))
print("按类型:", kinds)
print(f"长度 平均 {sum(lens)//len(lens)} 字符, 最短 {min(lens)}, 最长 {max(lens)}")
print("覆盖事项数:", len({c['item'] for c in chunks}))
print("落盘:", OUT)