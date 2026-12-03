# -*- coding: utf-8 -*-
"""生成 pandoc 用的中文论文样式模板。

做法：拿 pandoc 自带的 reference.docx 当底子，改 Normal / 标题 / 表格等样式，
输出 styles/thesis-a4.docx（一级标题不另起页）和 thesis-a4-chapters.docx（另起页）。

用法：
  python make_reference.py --pandoc <pandoc.exe 路径> [--out <输出目录>]
"""
import argparse
import os
import subprocess
import sys
import tempfile

from docx import Document
from docx.shared import Pt, Cm
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.style import WD_STYLE_TYPE
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

SONG = "宋体"
HEI = "黑体"
LATIN = "Times New Roman"
MONO = "Consolas"


# ---------- 底层小工具 ----------

def style_rfonts(style):
    rpr = style.element.get_or_add_rPr()
    rf = rpr.find(qn("w:rFonts"))
    if rf is None:
        rf = OxmlElement("w:rFonts")
        rpr.insert(0, rf)
    return rf


def set_fonts(style, latin=LATIN, ea=SONG):
    rf = style_rfonts(style)
    for attr, val in (("w:ascii", latin), ("w:hAnsi", latin), ("w:eastAsia", ea), ("w:cs", latin)):
        rf.set(qn(attr), val)
    # 去掉主题字体引用，否则 Word 会优先用主题字体，中文会跳成默认字体
    for attr in ("w:asciiTheme", "w:hAnsiTheme", "w:eastAsiaTheme", "w:cstheme"):
        if rf.get(qn(attr)) is not None:
            del rf.attrib[qn(attr)]


def set_indent_chars(style, chars=0, base_pt=12.0):
    ppr = style.element.get_or_add_pPr()
    ind = ppr.find(qn("w:ind"))
    if chars <= 0:
        if ind is not None:
            for attr in ("w:firstLineChars", "w:firstLine", "w:leftChars", "w:left"):
                if ind.get(qn(attr)) is not None:
                    del ind.attrib[qn(attr)]
        return
    if ind is None:
        ind = OxmlElement("w:ind")
        ppr.append(ind)
    ind.set(qn("w:firstLineChars"), str(int(chars * 100)))
    ind.set(qn("w:firstLine"), str(int(base_pt * chars * 20)))  # 1pt = 20 twips


def set_spacing(style, line=1.5, before=0, after=0):
    pf = style.paragraph_format
    pf.line_spacing = line
    pf.space_before = Pt(before)
    pf.space_after = Pt(after)


def add_page_number_field(section):
    footer = section.footer
    footer.is_linked_to_previous = False
    p = footer.paragraphs[0] if footer.paragraphs else footer.add_paragraph()
    if "PAGE" in p._p.xml:
        return
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(0)

    def run_with(el):
        r = p.add_run()
        r._r.append(el)
        return r

    begin = OxmlElement("w:fldChar"); begin.set(qn("w:fldCharType"), "begin")
    run_with(begin)
    instr = OxmlElement("w:instrText"); instr.set(qn("xml:space"), "preserve"); instr.text = " PAGE "
    run_with(instr)
    sep = OxmlElement("w:fldChar"); sep.set(qn("w:fldCharType"), "separate")
    run_with(sep)
    p.add_run("1")
    end = OxmlElement("w:fldChar"); end.set(qn("w:fldCharType"), "end")
    run_with(end)

    for r in p.runs:
        rpr = r._r.get_or_add_rPr()
        rf = OxmlElement("w:rFonts")
        rf.set(qn("w:ascii"), LATIN)
        rf.set(qn("w:hAnsi"), LATIN)
        rf.set(qn("w:eastAsia"), SONG)
        rpr.insert(0, rf)
        sz = OxmlElement("w:sz"); sz.set(qn("w:val"), "21")
        rpr.append(sz)


def set_doc_defaults(doc):
    styles_el = doc.styles.element
    dd = styles_el.find(qn("w:docDefaults"))
    if dd is None:
        return
    rpr_default = dd.find(qn("w:rPrDefault"))
    if rpr_default is None:
        return
    rpr = rpr_default.find(qn("w:rPr"))
    if rpr is None:
        rpr = OxmlElement("w:rPr")
        rpr_default.append(rpr)
    rf = rpr.find(qn("w:rFonts"))
    if rf is None:
        rf = OxmlElement("w:rFonts")
        rpr.insert(0, rf)
    rf.set(qn("w:ascii"), LATIN)
    rf.set(qn("w:hAnsi"), LATIN)
    rf.set(qn("w:eastAsia"), SONG)
    rf.set(qn("w:cs"), LATIN)
    for attr in ("w:asciiTheme", "w:hAnsiTheme", "w:eastAsiaTheme", "w:cstheme"):
        if rf.get(qn(attr)) is not None:
            del rf.attrib[qn(attr)]

    # 语言标记：东亚部分标成 zh-CN，Word 里中文就不会被当成拼写错误划红线。
    # （不用 pandoc 的 -M lang，那个会去找 pandoc 自带的中文翻译文件，精简版没有）
    lang = rpr.find(qn("w:lang"))
    if lang is None:
        lang = OxmlElement("w:lang")
        rpr.append(lang)
    lang.set(qn("w:val"), "en-US")
    lang.set(qn("w:eastAsia"), "zh-CN")
    lang.set(qn("w:bidi"), "ar-SA")


# ---------- 样式方案 ----------

def build(pandoc, out_dir, chapter_break):
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".docx")
    tmp.close()
    try:
        with open(tmp.name, "wb") as fh:
            subprocess.run(
                [pandoc, "--print-default-data-file", "reference.docx"],
                stdout=fh, check=True,
            )
        doc = Document(tmp.name)
        # 注意：不能写 doc.styles["Heading 1"]，python-docx 会按 BabelFish 小写化去查，
        # 而 pandoc 模板里的 w:name 是 "Heading 1"，查不到。直接按 name 建索引。
        by_name = {s.name: s for s in doc.styles}

        def st(name):
            return by_name.get(name)

        set_doc_defaults(doc)

        body = st("Normal")
        if body is not None:
            set_fonts(body, ea=SONG)
            body.font.size = Pt(12)
            set_spacing(body, 1.5, 0, 0)
            set_indent_chars(body, 0)

        for name in ("Body Text", "First Paragraph", "Abstract", "Bibliography"):
            s = st(name)
            if s is None:
                continue
            set_fonts(s, ea=SONG)
            s.font.size = Pt(12)
            set_spacing(s, 1.5, 0, 0)
            set_indent_chars(s, 2, 12)

        # 列表、表格单元格里的紧凑段落：不缩进、行距 1.25 省纸
        compact = st("Compact")
        if compact is not None:
            set_fonts(compact, ea=SONG)
            compact.font.size = Pt(12)
            set_spacing(compact, 1.25, 0, 0)
            set_indent_chars(compact, 0)

        heading_specs = [
            ("Heading 1", 16, WD_ALIGN_PARAGRAPH.CENTER, 12, 12),
            ("Heading 2", 14, WD_ALIGN_PARAGRAPH.LEFT, 12, 6),
            ("Heading 3", 12, WD_ALIGN_PARAGRAPH.LEFT, 6, 3),
            ("Heading 4", 12, WD_ALIGN_PARAGRAPH.LEFT, 6, 3),
            ("Heading 5", 12, WD_ALIGN_PARAGRAPH.LEFT, 6, 3),
            ("Heading 6", 12, WD_ALIGN_PARAGRAPH.LEFT, 6, 3),
        ]
        for name, size, align, before, after in heading_specs:
            s = st(name)
            if s is None:
                continue
            set_fonts(s, ea=HEI)
            s.font.size = Pt(size)
            s.font.bold = False
            s.font.italic = False
            s.font.color.rgb = None
            set_spacing(s, 1.5, before, after)
            set_indent_chars(s, 0)
            s.paragraph_format.alignment = align
            s.paragraph_format.keep_with_next = True
            if name == "Heading 1" and chapter_break:
                s.paragraph_format.page_break_before = True

        title = st("Title")
        if title is not None:
            set_fonts(title, ea=HEI)
            title.font.size = Pt(22)
            title.font.bold = False
            set_spacing(title, 1.5, 0, 18)
            set_indent_chars(title, 0)
            title.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER

        for name, size in (("Subtitle", 14), ("Author", 12), ("Date", 12)):
            s = st(name)
            if s is None:
                continue
            set_fonts(s, ea=SONG)
            s.font.size = Pt(size)
            set_spacing(s, 1.5, 0, 6)
            set_indent_chars(s, 0)
            s.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER

        for name in ("Caption", "Image Caption", "Table Caption"):
            s = st(name)
            if s is None:
                continue
            set_fonts(s, ea=SONG)
            s.font.size = Pt(10.5)
            set_spacing(s, 1.25, 3, 6)
            set_indent_chars(s, 0)
            s.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER

        table = st("Table")
        if table is not None:
            set_fonts(table, ea=SONG)
            table.font.size = Pt(10.5)
            set_indent_chars(table, 0)

        footnote = st("Footnote Text")
        if footnote is not None:
            set_fonts(footnote, ea=SONG)
            footnote.font.size = Pt(9)
            set_spacing(footnote, 1.0, 0, 0)
            set_indent_chars(footnote, 0)

        for name in ("Source Code", "Verbatim Char"):
            s = st(name)
            if s is None:
                if name != "Source Code":
                    continue
                # pandoc 的模板里没有这个样式，它会在写文档时自己塞一个默认样式的进来；
                # 先在这里建好，它就会沿用我们的字体。
                s = doc.styles.add_style("Source Code", WD_STYLE_TYPE.PARAGRAPH)
                by_name["Source Code"] = s
            # 西文等宽，中文用宋体，否则代码块里的中文会走字体回退，字距忽宽忽窄
            set_fonts(s, latin=MONO, ea=SONG)
            s.font.size = Pt(9)
            set_indent_chars(s, 0)
            if name == "Source Code":
                set_spacing(s, 1.0, 3, 3)

        for section in doc.sections:
            section.page_width = Cm(21.0)
            section.page_height = Cm(29.7)
            section.top_margin = Cm(2.54)
            section.bottom_margin = Cm(2.54)
            section.left_margin = Cm(3.0)
            section.right_margin = Cm(2.5)
            section.header_distance = Cm(1.5)
            section.footer_distance = Cm(1.75)
            add_page_number_field(section)

        os.makedirs(out_dir, exist_ok=True)
        name = "thesis-a4-chapters.docx" if chapter_break else "thesis-a4.docx"
        out = os.path.join(out_dir, name)
        doc.save(out)
        return out
    finally:
        try:
            os.unlink(tmp.name)
        except OSError:
            pass


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pandoc", required=True)
    ap.add_argument("--out", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "styles"))
    args = ap.parse_args()

    a = build(args.pandoc, args.out, chapter_break=False)
    b = build(args.pandoc, args.out, chapter_break=True)
    print("OK " + a)
    print("OK " + b)


if __name__ == "__main__":
    sys.exit(main())