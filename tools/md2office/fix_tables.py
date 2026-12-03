# -*- coding: utf-8 -*-
"""pandoc 输出 docx 后的表格整理：单元格五号 + 三线表 + 表头跨页重复。

Markdown 里表格的单元格段落会套用 pandoc 的 "Compact" 样式（小四），
中文论文一般是五号；另外默认是网格线，论文通常要三线表。

用法：
  python fix_tables.py <file.docx> [--grid]
有 python-docx 才能跑；跑不了就跳过，不影响 docx/pdf 生成。
"""
import sys

from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt

SONG = "宋体"
LATIN = "Times New Roman"


def get_table_style(doc):
    for st in doc.styles:
        if st.name == "Table Text":
            return st
    st = doc.styles.add_style("Table Text", WD_STYLE_TYPE.PARAGRAPH)
    st.font.size = Pt(10.5)
    st.font.name = LATIN
    rpr = st.element.get_or_add_rPr()
    rf = rpr.find(qn("w:rFonts"))
    if rf is None:
        rf = OxmlElement("w:rFonts")
        rpr.insert(0, rf)
    rf.set(qn("w:ascii"), LATIN)
    rf.set(qn("w:hAnsi"), LATIN)
    rf.set(qn("w:eastAsia"), SONG)
    rf.set(qn("w:cs"), LATIN)
    pf = st.paragraph_format
    pf.space_before = Pt(1.5)
    pf.space_after = Pt(1.5)
    pf.line_spacing = 1.15
    pf.first_line_indent = Pt(0)
    return st


def _insert_tbl_borders(tbl_pr, borders):
    """按 OOXML 顺序插到 tblLayout / tblCellMar / tblLook 之前。"""
    for tag in ("w:tblLayout", "w:tblCellMar", "w:tblLook"):
        node = tbl_pr.find(qn(tag))
        if node is not None:
            node.addprevious(borders)
            return
    tbl_pr.append(borders)


def apply_borders(table, grid=False):
    tbl_pr = table._tbl.tblPr
    for old in tbl_pr.findall(qn("w:tblBorders")):
        tbl_pr.remove(old)

    borders = OxmlElement("w:tblBorders")
    spec = [("top", 12), ("left", 4 if grid else 0), ("bottom", 12),
            ("right", 4 if grid else 0), ("insideH", 4 if grid else 0),
            ("insideV", 4 if grid else 0)]
    for edge, size in spec:
        el = OxmlElement("w:" + edge)
        if size:
            el.set(qn("w:val"), "single")
            el.set(qn("w:sz"), str(size))
            el.set(qn("w:space"), "0")
            el.set(qn("w:color"), "000000")
        else:
            el.set(qn("w:val"), "none")
            el.set(qn("w:sz"), "0")
            el.set(qn("w:space"), "0")
            el.set(qn("w:color"), "auto")
        borders.append(el)
    _insert_tbl_borders(tbl_pr, borders)

    if not grid and len(table.rows):
        for cell in table.rows[0].cells:
            tc_pr = cell._tc.get_or_add_tcPr()
            for old in tc_pr.findall(qn("w:tcBorders")):
                tc_pr.remove(old)
            box = OxmlElement("w:tcBorders")
            bottom = OxmlElement("w:bottom")
            bottom.set(qn("w:val"), "single")
            bottom.set(qn("w:sz"), "6")
            bottom.set(qn("w:space"), "0")
            bottom.set(qn("w:color"), "000000")
            box.append(bottom)
            shd = tc_pr.find(qn("w:shd"))
            if shd is not None:
                shd.addprevious(box)
            else:
                tc_pr.append(box)


def repeat_header(table):
    if not len(table.rows):
        return
    tr_pr = table.rows[0]._tr.get_or_add_trPr()
    if tr_pr.find(qn("w:tblHeader")) is None:
        tr_pr.append(OxmlElement("w:tblHeader"))


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    grid = "--grid" in sys.argv
    if not args:
        print("usage: python fix_tables.py <file.docx> [--grid]")
        return 2
    path = args[0]

    doc = Document(path)
    if not doc.tables:
        print("no tables")
        return 0

    style = get_table_style(doc)
    total_cells = 0
    for table in doc.tables:
        apply_borders(table, grid=grid)
        repeat_header(table)
        for row in table.rows:
            for cell in row.cells:
                for par in cell.paragraphs:
                    par.style = style
                    total_cells += 1
        # 表头加粗居中
        if len(table.rows):
            for cell in table.rows[0].cells:
                for par in cell.paragraphs:
                    par.alignment = WD_ALIGN_PARAGRAPH.CENTER
                    for run in par.runs:
                        run.bold = True
    doc.save(path)
    print("tables=%d cells=%d" % (len(doc.tables), total_cells))
    return 0


if __name__ == "__main__":
    sys.exit(main())