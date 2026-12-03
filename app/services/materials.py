"""材料清单核对：把「申请材料」知识块解析成结构化清单，和用户勾选对照。

纯规则、不调模型——材料名称是固定格式，正则比大模型稳，也不会编。
"""
import re

from app.core import db

# 原始格式：【事项】申请材料共9项：1. 购房合同（来源：申请人自备，1份），必要；2. ……
PAT = re.compile(r"(\d+)\.\s*(.+?)（来源：(.+?)，(\d+)份），(必要|非必要)")


def parse(text):
    out = []
    for m in PAT.finditer(text):
        out.append({"no": int(m.group(1)), "name": m.group(2).strip(),
                    "source": m.group(3).strip(), "copies": int(m.group(4)),
                    "required": m.group(5) == "必要"})
    if out:
        return out

    # 兜底：换一种写法时按「；」切，只取编号项
    body = text.split("：", 1)[-1] if "：" in text else text
    for seg in body.split("；"):
        m = re.match(r"\s*(\d+)\.\s*(.+)", seg.strip())
        if m:
            out.append({"no": int(m.group(1)), "name": m.group(2).strip(),
                        "source": "", "copies": 1, "required": True})
    return out


def load(item_name):
    """从库里取该事项的「申请材料」块并解析。没有材料块返回空清单。"""
    row = db.query("SELECT text FROM chunk WHERE item_name=%s AND kind='申请材料' LIMIT 1",
                   (item_name,), one=True)
    materials = parse(row["text"]) if row else []
    item = db.query("SELECT name, dept, url FROM item WHERE name=%s", (item_name,), one=True)
    return {"item": item, "materials": materials,
            "count": len(materials),
            "required_count": sum(1 for m in materials if m["required"])}


def check(materials, owned):
    """owned：勾选「已有」的材料名或编号。返回已备/缺失两组。"""
    owned = [str(o).strip() for o in owned if str(o).strip()]
    ok, missing = [], []
    for m in materials:
        hit = any(o == str(m["no"]) or o in m["name"] or m["name"] in o for o in owned)
        (ok if hit else missing).append(m)
    return ok, missing


def check_text(item_name, materials, ok, missing):
    lines = ["【%s】共 %d 项材料，已备 %d 项，缺 %d 项"
             % (item_name, len(materials), len(ok), len(missing))]
    if not missing:
        lines.append("  材料齐了，可以带原件去窗口。")
        return "\n".join(lines)

    lines.append("  还缺：")
    for m in missing:
        tag = "（%s，%d 份）" % (m["source"], m["copies"]) if m["source"] else ""
        lines.append("    - %s%s%s" % (m["name"], tag, "" if m["required"] else "（非必要）"))

    # 政府核发的材料一般不用自己准备，容易白跑一趟，单独提示
    issued = [m["name"] for m in missing if "政府" in m["source"] or "核发" in m["source"]]
    if issued:
        lines.append("  其中 %d 项由政府部门核发，一般可现场调取或先申领：%s"
                     % (len(issued), "、".join(issued)))
    return "\n".join(lines)


def export_text(item_name, materials, ok, missing):
    """导出成纯文本，前端直接下载；正式系统可换 PDF，但技术栈里没有 PDF 库，先不做。"""
    lines = ["材料清单：" + item_name, "-" * 40]
    for m in materials:
        mark = "√" if m in ok else "□"
        lines.append("%s %d. %s（%s，%d 份）%s"
                     % (mark, m["no"], m["name"], m["source"] or "自备", m["copies"],
                        "" if m["required"] else "  非必要"))
    lines.append("-" * 40)
    lines.append("缺 %d 项" % len(missing))
    return "\n".join(lines)