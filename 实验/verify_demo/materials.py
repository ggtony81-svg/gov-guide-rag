"""材料清单核对：把「申请材料」知识块解析成结构化清单，和用户勾选的对照。

这是任务书里「核对并导出材料清单」那个功能的最小闭环，只做解析 + 差集，不依赖任何模型。
"""
import re

# 原始格式：【事项】申请材料共6项：1. 名称（来源：申请人自备，1份），必要；2. ……
PAT = re.compile(r"(\d+)\.\s*(.+?)（来源：(.+?)，(\d+)份），(必要|非必要)")


def parse(text):
    out = []
    for m in PAT.finditer(text):
        out.append({
            "no": int(m.group(1)),
            "name": m.group(2).strip(),
            "source": m.group(3).strip(),
            "copies": int(m.group(4)),
            "required": m.group(5) == "必要",
        })
    if out:
        return out

    # 兜底：换一种写法时按「；」切，只取编号项
    body = text.split("：", 1)[-1] if "：" in text else text
    for seg in body.split("；"):
        m = re.match(r"\s*(\d+)\.\s*(.+)", seg.strip())
        if not m:
            continue
        out.append({"no": int(m.group(1)), "name": m.group(2).strip(),
                    "source": "", "copies": 1, "required": True})
    return out


def check(materials, owned):
    """owned 是用户勾选「已有」的材料名，允许部分匹配。"""
    owned = [o.strip() for o in owned if o and o.strip()]
    ok, missing = [], []
    for m in materials:
        hit = any(o in m["name"] or m["name"] in o for o in owned)
        (ok if hit else missing).append(m)
    return ok, missing


def render(item, materials, ok, missing):
    lines = ["【%s】共 %d 项材料，已备 %d 项，缺 %d 项"
             % (item, len(materials), len(ok), len(missing))]
    if missing:
        lines.append("  还缺：")
        for m in missing:
            tag = "（%s，%d 份）" % (m["source"], m["copies"]) if m["source"] else ""
            lines.append("    - %s%s%s" % (m["name"], tag, "" if m["required"] else "（非必要）"))
        issued = [m["name"] for m in missing if "政府" in m["source"] or "核发" in m["source"]]
        if issued:
            lines.append("  其中由政府部门核发的 %d 项，一般不用自己提供，可现场调取或先申领：%s"
                         % (len(issued), "、".join(issued)))
    else:
        lines.append("  材料齐了，可以带原件去窗口。")
    return "\n".join(lines)


def export_text(item, materials, ok, missing):
    """模拟「导出材料清单」——正式系统里落成 PDF/Word，这里先给纯文本。"""
    lines = ["材料清单：" + item, "-" * 40]
    for m in materials:
        mark = "√" if m in ok else "□"
        lines.append("%s %d. %s（%s，%d 份）%s"
                     % (mark, m["no"], m["name"], m["source"] or "自备", m["copies"],
                        "" if m["required"] else " 非必要"))
    lines.append("-" * 40)
    lines.append("缺 %d 项" % len(missing))
    return "\n".join(lines)
