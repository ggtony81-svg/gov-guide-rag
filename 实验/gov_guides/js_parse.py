"""江苏政务服务网办事指南解析器。"""
import re


def _txt(html):
    t = re.sub(r"<script.*?</script>", " ", html, flags=re.S)
    t = re.sub(r"<style.*?</style>", " ", t, flags=re.S)
    t = re.sub(r"<[^>]+>", " ", t)
    t = t.replace("&nbsp;", " ").replace("&amp;", "&").replace("&ldquo;", "“").replace("&rdquo;", "”")
    return re.sub(r"\s+", " ", t)


def _g(pat, txt, flags=0):
    m = re.search(pat, txt, flags)
    return m.group(1).strip() if m else ""


def parse(html, task_code=""):
    txt = _txt(html)
    d = {}
    d["事项名称"] = _g(r"<title>(.*?)</title>", html, re.S) or _g(r"^(.{2,40}?) 请选择", txt)
    d["事项类型"] = _g(r"事项类型\s*([^\s]{2,10})", txt)
    d["基本编码"] = _g(r"基本编码\s*(\d{8,})", txt)
    d["业务编码"] = _g(r"业务办理项编码\s*(\w{10,})", txt)
    d["行使层级"] = _g(r"行使层级\s*([^\s]{2,10})", txt)
    d["办理形式"] = _g(r"办理形式\s*([^ ]{2,30}?)\s", txt)
    d["到现场次数"] = _g(r"(\d+)\s*次\s*到现场次数", txt)
    d["实施主体"] = _g(r"实施主体\s*(.{2,40}?)\s*实施主体编码", txt)
    d["办理地点"] = _g(r"办理地点\s*(.{4,120}?)\s*办理时间", txt)
    d["办理时间"] = _g(r"办理时间\s*(.{4,80}?)\s*受理标准", txt)
    d["服务对象"] = _g(r"服务对象[：:]\s*([^\s：:]{1,10})", txt) or _g(r"服务对象\s*([^\s：:]{1,10})", txt)
    d["受理条件"] = _g(r"受理条件[：:]\s*(.{0,1500}?)\s*办理材料", txt, re.S)
    # 正文里的时限在「办件类型 承诺件 法定办结时限 X 个工作日 承诺办结时限 Y 个工作日」
    legs = re.findall(r"法定办结时限\s*(\d+)\s*个?(?:工作)?日", txt)
    proms = re.findall(r"承诺办结时限\s*(\d+)\s*个?(?:工作)?日", txt)
    d["法定办结时限"] = legs[-1] if legs else ""
    d["承诺办结时限"] = proms[-1] if proms else ""
    d["咨询方式"] = _g(r"咨询方式\s*([0-9\-（）()转、\s]{7,40})", txt)
    d["设定依据"] = _g(r"设定依据\s*(.{0,800}?)\s*(?:办理流程|常见问题|收费标准|$)", txt, re.S)

    # 材料清单：优先用「办理材料详情」逐块解析（结构最稳），退回到表格行
    mats = []
    for block in re.split(r"办理材料详情", txt)[1:]:
        name = _g(r"材料名称\s*(.{2,60}?)\s*材料类型", block)
        if not name:
            continue
        mats.append({
            "材料名称": name,
            "来源渠道": _g(r"来源渠道\s*(\S{2,10}?)\s*来源渠道说明", block),
            "份数": _g(r"纸质材料份数\s*(\d+)", block),
            "必要性": _g(r"材料必要性\s*(必要|非必要|容缺)", block),
        })
    if not mats:
        seg = _g(r"序号\s*材料名称\s*表格下载\s*(.{0,4000}?)\s*(?:办理材料详情|办理流程)", txt, re.S)
        for m in re.finditer(
            r"(\d{1,2})\s+([\u4e00-\u9fa5A-Za-z（）()、·\-—：:0-9\s]{3,60}?)\s+"
            r"(?:空白表格\s*)?(?:示例样表\s*)?(申请人自备|政府部门核发|其他|无)\s+"
            r"(?:(?P<num>\d+份)\s+)?(必要|非必要|容缺)",
            seg,
        ):
            mats.append({"序号": m.group(1), "材料名称": m.group(2).strip(),
                         "来源渠道": m.group(3), "份数": m.group("num") or "",
                         "必要性": m.group(5)})
    d["申请材料"] = mats

    # 流程环节（表头「序号 环节名称 办理时限 审批标准」）
    flow = []
    fseg = _g(r"序号\s*环节名称\s*办理时限\s*审批标准\s*(.{0,3000}?)\s*(?:办理时限\s*办件类型|收费情况|审批结果)",
              txt, re.S)
    for m in re.finditer(r"(\d{1,2})\s+([\u4e00-\u9fa5]{2,10})\s+(\d+)\s*(?:个)?工作日", fseg):
        flow.append({"序号": m.group(1), "环节": m.group(2), "时限(工作日)": m.group(3)})
    d["办理流程"] = flow
    d["_text"] = txt
    return d