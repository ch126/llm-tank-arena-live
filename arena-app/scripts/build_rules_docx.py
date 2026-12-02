#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
将 arena-app/docs/ 下 4 份官方 Markdown 规则文档整理为排版精良、分章节的 Word 手册：
  1. 赛程与比赛规则.md     -> 第一章 赛程与比赛规则
  2. AI代码规范.md         -> 第二章 AI 代码规范与物理环境白皮书
  3. 参赛指导手册.md       -> 第三章 共创者参赛指导手册
  4. 官方初始提示词.md     -> 第四章 官方初始规则提示词
输出：arena-app/docs/AI对抗竞技场_完整规则手册.docx
"""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import List, Tuple

from docx import Document
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Cm, Pt, RGBColor

ROOT_DIR = Path(__file__).resolve().parent.parent
DOCS_DIR = ROOT_DIR / 'docs'
OUTPUT_PATH = DOCS_DIR / 'AI对抗竞技场_完整规则手册.docx'

CHAPTERS = [
    {
        'num': '01',
        'cn': '第一章',
        'title': '赛程与比赛规则',
        'subtitle': '4 轮 × 10 局同步竞技赛制、动态迷宫、公平性铁律与综合计分公式',
        'file': DOCS_DIR / '赛程与比赛规则.md',
    },
    {
        'num': '02',
        'cn': '第二章',
        'title': 'AI 代码规范与物理环境白皮书',
        'subtitle': '沙盒硬预算、接口契约、obs 完整观测结构与 1:1 引擎物理参数表',
        'file': DOCS_DIR / 'AI代码规范.md',
    },
    {
        'num': '03',
        'cn': '第三章',
        'title': '共创者参赛指导手册',
        'subtitle': '开赛前离线体检、一键转写 Prompt、报错排查与 60 分钟四轮进化打法',
        'file': DOCS_DIR / '参赛指导手册.md',
    },
    {
        'num': '04',
        'cn': '第四章',
        'title': '官方初始规则提示词',
        'subtitle': '完整校准版 PROMPT_template（直接复制给任意 AI 生成合规强力 v0 代码）',
        'file': DOCS_DIR / '官方初始提示词.md',
    },
]

# 颜色常量
HEX_NAVY = '162447'
HEX_BLUE = '1F4E79'
HEX_GOLD = 'B8860B'
HEX_TEXT = '1F2937'
HEX_MUTED = '64748B'
HEX_CODE_BG = 'F4F6FA'
HEX_QUOTE_BG = 'FFFBEB'
HEX_ALT_ROW = 'F8FAFC'
HEX_BORDER = 'CBD5E1'

RGB_NAVY = RGBColor(0x16, 0x24, 0x47)
RGB_BLUE = RGBColor(0x1F, 0x4E, 0x79)
RGB_GOLD = RGBColor(0xB8, 0x86, 0x0B)
RGB_TEXT = RGBColor(0x1F, 0x29, 0x37)
RGB_MUTED = RGBColor(0x64, 0x74, 0x8B)
RGB_WHITE = RGBColor(0xFF, 0xFF, 0xFF)
RGB_CODE = RGBColor(0x0F, 0x17, 0x2A)

FONT_CN = '微软雅黑'
FONT_LATIN = 'Segoe UI'
FONT_CODE = 'Consolas'


# ────────────────────────── XML / 样式工具 ──────────────────────────

def set_run_font(run, latin_font: str = FONT_LATIN, east_asia: str = FONT_CN,
                 size_pt: float | None = None, color: RGBColor | None = None,
                 bold: bool | None = None, italic: bool | None = None):
    if size_pt is not None:
        run.font.size = Pt(size_pt)
    if color is not None:
        run.font.color.rgb = color
    if bold is not None:
        run.bold = bold
    if italic is not None:
        run.italic = italic
    run.font.name = latin_font
    rPr = run._element.get_or_add_rPr()
    rFonts = rPr.find(qn('w:rFonts'))
    if rFonts is None:
        rFonts = OxmlElement('w:rFonts')
        rPr.insert(0, rFonts)
    rFonts.set(qn('w:ascii'), latin_font)
    rFonts.set(qn('w:hAnsi'), latin_font)
    rFonts.set(qn('w:eastAsia'), east_asia)
    rFonts.set(qn('w:cs'), latin_font)


def set_paragraph_shading(paragraph, fill_hex: str):
    pPr = paragraph._p.get_or_add_pPr()
    shd = pPr.find(qn('w:shd'))
    if shd is not None:
        pPr.remove(shd)
    pPr.append(parse_xml(f'<w:shd {nsdecls("w")} w:val="clear" w:color="auto" w:fill="{fill_hex}"/>'))


def set_paragraph_borders(paragraph, *, top=None, bottom=None, left=None, right=None):
    pPr = paragraph._p.get_or_add_pPr()
    pBdr = pPr.find(qn('w:pBdr'))
    if pBdr is not None:
        pPr.remove(pBdr)
    pBdr = OxmlElement('w:pBdr')
    for side, spec in (('top', top), ('left', left), ('bottom', bottom), ('right', right)):
        if spec:
            sz, color, space = spec
            el = OxmlElement(f'w:{side}')
            el.set(qn('w:val'), 'single')
            el.set(qn('w:sz'), str(sz))
            el.set(qn('w:space'), str(space))
            el.set(qn('w:color'), color)
            pBdr.append(el)
    pPr.append(pBdr)


def set_cell_shading(cell, fill_hex: str):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = tcPr.find(qn('w:shd'))
    if shd is not None:
        tcPr.remove(shd)
    tcPr.append(parse_xml(f'<w:shd {nsdecls("w")} w:val="clear" w:color="auto" w:fill="{fill_hex}"/>'))


def set_cell_margins(cell, top=100, bottom=100, left=140, right=140):
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = tcPr.find(qn('w:tcMar'))
    if tcMar is not None:
        tcPr.remove(tcMar)
    tcMar = OxmlElement('w:tcMar')
    for side, val in (('top', top), ('bottom', bottom), ('left', left), ('right', right)):
        node = OxmlElement(f'w:{side}')
        node.set(qn('w:w'), str(val))
        node.set(qn('w:type'), 'dxa')
        tcMar.append(node)
    tcPr.append(tcMar)


def set_cell_borders(cell, *, top=None, bottom=None, left=None, right=None):
    tcPr = cell._tc.get_or_add_tcPr()
    tcBorders = tcPr.find(qn('w:tcBorders'))
    if tcBorders is not None:
        tcPr.remove(tcBorders)
    tcBorders = OxmlElement('w:tcBorders')
    for side, spec in (('top', top), ('left', left), ('bottom', bottom), ('right', right)):
        el = OxmlElement(f'w:{side}')
        if spec is None:
            el.set(qn('w:val'), 'none')
        else:
            val, sz, color = spec
            el.set(qn('w:val'), val)
            el.set(qn('w:sz'), str(sz))
            el.set(qn('w:space'), '0')
            el.set(qn('w:color'), color)
        tcBorders.append(el)
    tcPr.append(tcBorders)


def set_row_cant_split(row):
    trPr = row._tr.get_or_add_trPr()
    if trPr.find(qn('w:cantSplit')) is None:
        trPr.append(OxmlElement('w:cantSplit'))


def set_row_header(row):
    trPr = row._tr.get_or_add_trPr()
    if trPr.find(qn('w:tblHeader')) is None:
        trPr.append(OxmlElement('w:tblHeader'))


def add_field(paragraph, instr: str, placeholder: str = '',
              size_pt: float = 9.5, color: RGBColor = RGB_MUTED, dirty: bool = False):
    run_begin = paragraph.add_run()
    set_run_font(run_begin, size_pt=size_pt, color=color)
    fld_begin = OxmlElement('w:fldChar')
    fld_begin.set(qn('w:fldCharType'), 'begin')
    if dirty:
        fld_begin.set(qn('w:dirty'), 'true')
    run_begin._r.append(fld_begin)

    run_instr = paragraph.add_run()
    set_run_font(run_instr, size_pt=size_pt, color=color)
    instr_el = OxmlElement('w:instrText')
    instr_el.set(qn('xml:space'), 'preserve')
    instr_el.text = f' {instr} '
    run_instr._r.append(instr_el)

    run_sep = paragraph.add_run()
    set_run_font(run_sep, size_pt=size_pt, color=color)
    fld_sep = OxmlElement('w:fldChar')
    fld_sep.set(qn('w:fldCharType'), 'separate')
    run_sep._r.append(fld_sep)

    if placeholder:
        run_ph = paragraph.add_run(placeholder)
        set_run_font(run_ph, size_pt=size_pt, color=color)

    run_end = paragraph.add_run()
    set_run_font(run_end, size_pt=size_pt, color=color)
    fld_end = OxmlElement('w:fldChar')
    fld_end.set(qn('w:fldCharType'), 'end')
    run_end._r.append(fld_end)


def enable_update_fields_on_open(doc: Document):
    settings = doc.settings.element
    existing = settings.find(qn('w:updateFields'))
    if existing is None:
        uf = OxmlElement('w:updateFields')
        uf.set(qn('w:val'), 'true')
        settings.append(uf)
    else:
        existing.set(qn('w:val'), 'true')


# ────────────────────────── 行内 Markdown 解析 ──────────────────────────

# 匹配：**...**（内含反引号或普通文本）、`...`、孤立成对斜体 *...*（不误伤 BFS/A*）
INLINE_TOKEN_RE = re.compile(
    r'\*\*(?P<bold>.+?)\*\*'
    r'|`(?P<code>[^`\n]+?)`'
    r'|(?<!\*)\*(?!\s|\*)(?P<italic>[^\n*]+?)(?<!\s)\*(?!\*)'
)


def append_inline_runs(paragraph, text: str, *, base_size: float = 10.5,
                       base_color: RGBColor = RGB_TEXT, base_bold: bool = False,
                       code_size: float | None = None):
    c_size = code_size if code_size is not None else max(8.5, base_size - 1.0)
    pos = 0
    for m in INLINE_TOKEN_RE.finditer(text):
        if m.start() > pos:
            r = paragraph.add_run(text[pos:m.start()])
            set_run_font(r, size_pt=base_size, color=base_color, bold=base_bold)
        if m.group('bold') is not None:
            inner = m.group('bold')
            # 处理加粗内部嵌套反引号，如 **`9 × 9`** 或 **`≤ 8 ms`**
            sub_pos = 0
            for cm in re.finditer(r'`([^`\n]+?)`', inner):
                if cm.start() > sub_pos:
                    r = paragraph.add_run(inner[sub_pos:cm.start()])
                    set_run_font(r, size_pt=base_size, color=base_color, bold=True)
                rc = paragraph.add_run(cm.group(1))
                set_run_font(rc, latin_font=FONT_CODE, east_asia=FONT_CN,
                             size_pt=c_size, color=RGB_BLUE if base_color != RGB_WHITE else RGB_WHITE,
                             bold=True)
                sub_pos = cm.end()
            if sub_pos < len(inner):
                r = paragraph.add_run(inner[sub_pos:])
                set_run_font(r, size_pt=base_size, color=base_color, bold=True)
        elif m.group('code') is not None:
            rc = paragraph.add_run(m.group('code'))
            set_run_font(rc, latin_font=FONT_CODE, east_asia=FONT_CN,
                         size_pt=c_size,
                         color=RGB_BLUE if base_color != RGB_WHITE else RGB_WHITE,
                         bold=base_bold)
        elif m.group('italic') is not None:
            ri = paragraph.add_run(m.group('italic'))
            set_run_font(ri, size_pt=base_size, color=RGB_MUTED if base_color == RGB_TEXT else base_color,
                         bold=base_bold, italic=True)
        pos = m.end()

    if pos < len(text):
        r = paragraph.add_run(text[pos:])
        set_run_font(r, size_pt=base_size, color=base_color, bold=base_bold)


def strip_md_inline(text: str) -> str:
    """提取纯文本标题（用于目录导览表等静态索引）"""
    text = re.sub(r'\*\*(.+?)\*\*', r'\1', text)
    text = re.sub(r'`([^`]+?)`', r'\1', text)
    text = re.sub(r'(?<!\*)\*(?!\s|\*)([^\n*]+?)(?<!\s)\*(?!\*)', r'\1', text)
    return text.strip()


# ────────────────────────── 文档基础配置与封面/目录 ──────────────────────────

def configure_document(doc: Document):
    enable_update_fields_on_open(doc)
    sec = doc.sections[0]
    sec.page_width = Cm(21.0)
    sec.page_height = Cm(29.7)
    sec.top_margin = Cm(2.35)
    sec.bottom_margin = Cm(2.35)
    sec.left_margin = Cm(2.5)
    sec.right_margin = Cm(2.5)
    sec.header_distance = Cm(1.25)
    sec.footer_distance = Cm(1.25)
    sec.different_first_page_header_footer = True

    normal = doc.styles['Normal']
    normal.font.name = FONT_LATIN
    normal.font.size = Pt(10.5)
    normal.font.color.rgb = RGB_TEXT
    rPr = normal.element.get_or_add_rPr()
    rFonts = rPr.find(qn('w:rFonts'))
    if rFonts is None:
        rFonts = OxmlElement('w:rFonts')
        rPr.insert(0, rFonts)
    rFonts.set(qn('w:ascii'), FONT_LATIN)
    rFonts.set(qn('w:hAnsi'), FONT_LATIN)
    rFonts.set(qn('w:eastAsia'), FONT_CN)

    # 页眉
    hdr = sec.header
    hp = hdr.paragraphs[0]
    hp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    hp.paragraph_format.space_after = Pt(4)
    hr = hp.add_run('AI 对抗竞技场 · 完整规则与参赛手册')
    set_run_font(hr, size_pt=8.5, color=RGB_MUTED)
    set_paragraph_borders(hp, bottom=(4, HEX_BORDER, 4))

    # 页脚：第 X 页 / 共 Y 页
    ftr = sec.footer
    fp = ftr.paragraphs[0]
    fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    fp.paragraph_format.space_before = Pt(4)
    set_paragraph_borders(fp, top=(4, HEX_BORDER, 4))
    r1 = fp.add_run('第 ')
    set_run_font(r1, size_pt=9.0, color=RGB_MUTED)
    add_field(fp, 'PAGE', '1', size_pt=9.0, color=RGB_MUTED)
    r2 = fp.add_run(' 页  /  共 ')
    set_run_font(r2, size_pt=9.0, color=RGB_MUTED)
    add_field(fp, 'NUMPAGES', '1', size_pt=9.0, color=RGB_MUTED)
    r3 = fp.add_run(' 页')
    set_run_font(r3, size_pt=9.0, color=RGB_MUTED)


def build_cover_page(doc: Document):
    # 顶部双色条
    bar = doc.add_paragraph()
    bar.paragraph_format.space_before = Pt(18)
    bar.paragraph_format.space_after = Pt(34)
    set_paragraph_borders(bar, top=(24, HEX_NAVY, 2), bottom=(12, HEX_GOLD, 2))
    r_tag = bar.add_run('LLM TANK ARENA  ·  OFFICIAL CO-CREATOR EDITION')
    set_run_font(r_tag, size_pt=9.5, color=RGB_GOLD, bold=True)

    # 主标题
    p_title = doc.add_paragraph()
    p_title.paragraph_format.space_before = Pt(10)
    p_title.paragraph_format.space_after = Pt(8)
    r_title = p_title.add_run('AI 对抗竞技场')
    set_run_font(r_title, size_pt=28, color=RGB_NAVY, bold=True)

    # 副标题
    p_sub = doc.add_paragraph()
    p_sub.paragraph_format.space_before = Pt(0)
    p_sub.paragraph_format.space_after = Pt(18)
    r_sub = p_sub.add_run('共创者真人竞技版 · 完整规则与参赛手册')
    set_run_font(r_sub, size_pt=15.5, color=RGB_BLUE, bold=True)

    # 引言摘要
    p_desc = doc.add_paragraph()
    p_desc.paragraph_format.space_before = Pt(0)
    p_desc.paragraph_format.space_after = Pt(26)
    p_desc.paragraph_format.line_spacing = 1.35
    r_desc = p_desc.add_run(
        '本手册整合竞技场官方四份核心规则文档，涵盖赛程赛制与计分模型、'
        'AI 单文件沙盒代码规范与 1:1 物理引擎参数、从零上场到四轮迭代的参赛攻略，'
        '以及可直接发送给大模型生成初版代码的标准初始提示词。'
    )
    set_run_font(r_desc, size_pt=10.5, color=RGB_MUTED)

    # 四章概览卡片表
    tbl = doc.add_table(rows=len(CHAPTERS) + 1, cols=3)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    widths = [Cm(2.5), Cm(5.3), Cm(8.2)]

    headers = ['章节', '核心文档', '内容定位与关键信息']
    hdr_row = tbl.rows[0]
    set_row_cant_split(hdr_row)
    for idx, text in enumerate(headers):
        cell = hdr_row.cells[idx]
        cell.width = widths[idx]
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        set_cell_shading(cell, HEX_NAVY)
        set_cell_margins(cell, top=110, bottom=110, left=140, right=140)
        set_cell_borders(
            cell,
            top=('single', 6, HEX_NAVY),
            bottom=('single', 12, HEX_GOLD),
            left=('single', 4, HEX_NAVY),
            right=('single', 4, HEX_NAVY),
        )
        cp = cell.paragraphs[0]
        cp.paragraph_format.space_before = Pt(0)
        cp.paragraph_format.space_after = Pt(0)
        rr = cp.add_run(text)
        set_run_font(rr, size_pt=10, color=RGB_WHITE, bold=True)

    for r_idx, ch in enumerate(CHAPTERS, start=1):
        row = tbl.rows[r_idx]
        set_row_cant_split(row)
        bg = 'FFFFFF' if r_idx % 2 == 1 else HEX_ALT_ROW
        vals = [f'{ch["cn"]}\nCH.{ch["num"]}', ch['title'], ch['subtitle']]
        for c_idx, val in enumerate(vals):
            cell = row.cells[c_idx]
            cell.width = widths[c_idx]
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            set_cell_shading(cell, bg)
            set_cell_margins(cell, top=120, bottom=120, left=140, right=140)
            set_cell_borders(
                cell,
                top=('single', 4, HEX_BORDER),
                bottom=('single', 4, HEX_BORDER),
                left=('single', 4, HEX_BORDER),
                right=('single', 4, HEX_BORDER),
            )
            cp = cell.paragraphs[0]
            cp.paragraph_format.space_before = Pt(0)
            cp.paragraph_format.space_after = Pt(0)
            cp.paragraph_format.line_spacing = 1.25
            if c_idx == 0:
                cp.alignment = WD_ALIGN_PARAGRAPH.CENTER
                lines = val.split('\n')
                ra = cp.add_run(lines[0])
                set_run_font(ra, size_pt=10, color=RGB_NAVY, bold=True)
                cp.add_run('\n')
                rb = cp.add_run(lines[1])
                set_run_font(rb, size_pt=8.5, color=RGB_GOLD, bold=True)
            elif c_idx == 1:
                rr = cp.add_run(val)
                set_run_font(rr, size_pt=10, color=RGB_NAVY, bold=True)
            else:
                rr = cp.add_run(val)
                set_run_font(rr, size_pt=9.5, color=RGB_TEXT)

    # 底部参数摘要块
    p_meta = doc.add_paragraph()
    p_meta.paragraph_format.space_before = Pt(42)
    p_meta.paragraph_format.space_after = Pt(0)
    p_meta.paragraph_format.line_spacing = 1.4
    set_paragraph_borders(p_meta, top=(8, HEX_BORDER, 8))
    meta_lines = [
        ('适用赛制：', '4 轮 × 10 局同步共创竞技（全赛 40 局 · 至多 3 次版本迭代 v0 → v3）'),
        ('算力硬线：', '加载与 init ≤ 500 ms · 热身 ≤ 150 ms · 稳态 ≤ 50 ms · 迷宫预检均帧 ≤ 8 ms'),
        ('收录文档：', '赛程与比赛规则 / AI代码规范 / 参赛指导手册 / 官方初始提示词（四合一完整版）'),
    ]
    for i, (k, v) in enumerate(meta_lines):
        if i > 0:
            p_meta.add_run('\n')
        rk = p_meta.add_run(k)
        set_run_font(rk, size_pt=9.5, color=RGB_NAVY, bold=True)
        rv = p_meta.add_run(v)
        set_run_font(rv, size_pt=9.5, color=RGB_MUTED)

    doc.add_page_break()


def extract_chapter_outline(md_path: Path) -> List[str]:
    text = md_path.read_text(encoding='utf-8')
    in_code = False
    items = []
    for raw in text.splitlines():
        s = raw.strip()
        if s.startswith('```'):
            in_code = not in_code
            continue
        if in_code:
            continue
        if s.startswith('## '):
            items.append(strip_md_inline(s[3:]))
    return items


def build_toc_page(doc: Document):
    p_hdr = doc.add_paragraph()
    p_hdr.paragraph_format.space_before = Pt(4)
    p_hdr.paragraph_format.space_after = Pt(6)
    set_paragraph_borders(p_hdr, bottom=(12, HEX_BLUE, 6))
    r_toc = p_hdr.add_run('目  录')
    set_run_font(r_toc, size_pt=18, color=RGB_NAVY, bold=True)

    p_tip = doc.add_paragraph()
    p_tip.paragraph_format.space_before = Pt(2)
    p_tip.paragraph_format.space_after = Pt(10)
    r_tip = p_tip.add_run('提示：打开文档时 Word 将自动刷新页码；如未自动刷新，可在下方目录区域右键选择“更新域”。')
    set_run_font(r_tip, size_pt=8.5, color=RGB_MUTED, italic=True)

    # Word 原生自动目录域
    p_field = doc.add_paragraph()
    p_field.paragraph_format.space_before = Pt(4)
    p_field.paragraph_format.space_after = Pt(18)
    add_field(
        p_field,
        'TOC \\o "1-3" \\h \\z \\u',
        placeholder='[Word 自动目录域：请右键“更新域”显示各章节最新页码]',
        size_pt=10,
        color=RGB_MUTED,
        dirty=True,
    )

    # 静态全书分章结构导览（确保在任意阅读器中都能清晰看到章节脉络）
    p_guide = doc.add_paragraph()
    p_guide.paragraph_format.space_before = Pt(8)
    p_guide.paragraph_format.space_after = Pt(8)
    p_guide.paragraph_format.keep_with_next = True
    r_g = p_guide.add_run('全书分章节结构总览')
    set_run_font(r_g, size_pt=12, color=RGB_BLUE, bold=True)

    tbl = doc.add_table(rows=len(CHAPTERS) + 1, cols=2)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    widths = [Cm(5.2), Cm(10.8)]

    hrow = tbl.rows[0]
    set_row_cant_split(hrow)
    for idx, label in enumerate(['章节名称', '包含主要小节']):
        c = hrow.cells[idx]
        c.width = widths[idx]
        set_cell_shading(c, HEX_BLUE)
        set_cell_margins(c, top=90, bottom=90, left=130, right=130)
        set_cell_borders(
            c,
            top=('single', 6, HEX_BLUE),
            bottom=('single', 8, HEX_GOLD),
            left=('single', 4, HEX_BLUE),
            right=('single', 4, HEX_BLUE),
        )
        cp = c.paragraphs[0]
        cp.paragraph_format.space_before = Pt(0)
        cp.paragraph_format.space_after = Pt(0)
        rr = cp.add_run(label)
        set_run_font(rr, size_pt=9.5, color=RGB_WHITE, bold=True)

    for idx, ch in enumerate(CHAPTERS, start=1):
        row = tbl.rows[idx]
        set_row_cant_split(row)
        bg = 'FFFFFF' if idx % 2 == 1 else HEX_ALT_ROW
        outline = extract_chapter_outline(ch['file'])
        sec_text = '  |  '.join(outline) if outline else '完整规则提示词正文（可直接复制使用）'

        c0 = row.cells[0]
        c0.width = widths[0]
        c0.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        set_cell_shading(c0, bg)
        set_cell_margins(c0, top=100, bottom=100, left=130, right=130)
        set_cell_borders(
            c0,
            top=('single', 4, HEX_BORDER),
            bottom=('single', 4, HEX_BORDER),
            left=('single', 4, HEX_BORDER),
            right=('single', 4, HEX_BORDER),
        )
        p0 = c0.paragraphs[0]
        p0.paragraph_format.space_before = Pt(0)
        p0.paragraph_format.space_after = Pt(0)
        r0 = p0.add_run(f'{ch["cn"]}  {ch["title"]}')
        set_run_font(r0, size_pt=9.5, color=RGB_NAVY, bold=True)

        c1 = row.cells[1]
        c1.width = widths[1]
        c1.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        set_cell_shading(c1, bg)
        set_cell_margins(c1, top=100, bottom=100, left=130, right=130)
        set_cell_borders(
            c1,
            top=('single', 4, HEX_BORDER),
            bottom=('single', 4, HEX_BORDER),
            left=('single', 4, HEX_BORDER),
            right=('single', 4, HEX_BORDER),
        )
        p1 = c1.paragraphs[0]
        p1.paragraph_format.space_before = Pt(0)
        p1.paragraph_format.space_after = Pt(0)
        p1.paragraph_format.line_spacing = 1.25
        r1 = p1.add_run(sec_text)
        set_run_font(r1, size_pt=9.0, color=RGB_TEXT)

    doc.add_page_break()


# ────────────────────────── 正文元素渲染器 ──────────────────────────

def add_chapter_banner(doc: Document, ch: dict):
    p_tag = doc.add_paragraph()
    p_tag.paragraph_format.space_before = Pt(2)
    p_tag.paragraph_format.space_after = Pt(2)
    p_tag.paragraph_format.keep_with_next = True
    r_tag = p_tag.add_run(f'CHAPTER {ch["num"]}  ·  {ch["file"].name}')
    set_run_font(r_tag, size_pt=9.0, color=RGB_GOLD, bold=True)

    h1 = doc.add_heading(level=1)
    h1.paragraph_format.space_before = Pt(2)
    h1.paragraph_format.space_after = Pt(12)
    h1.paragraph_format.keep_with_next = True
    set_paragraph_borders(h1, bottom=(14, HEX_NAVY, 6))
    r_h1 = h1.add_run(f'{ch["cn"]}  {ch["title"]}')
    set_run_font(r_h1, size_pt=17.5, color=RGB_NAVY, bold=True)


def add_heading_2(doc: Document, raw_text: str):
    h2 = doc.add_heading(level=2)
    h2.paragraph_format.space_before = Pt(14)
    h2.paragraph_format.space_after = Pt(6)
    h2.paragraph_format.keep_with_next = True
    set_paragraph_borders(h2, bottom=(4, HEX_BORDER, 4))
    append_inline_runs(h2, raw_text, base_size=13.5, base_color=RGB_BLUE, base_bold=True, code_size=12.5)


def add_heading_3(doc: Document, raw_text: str):
    h3 = doc.add_heading(level=3)
    h3.paragraph_format.space_before = Pt(10)
    h3.paragraph_format.space_after = Pt(4)
    h3.paragraph_format.keep_with_next = True
    append_inline_runs(h3, raw_text, base_size=11.5, base_color=RGB_NAVY, base_bold=True, code_size=10.5)


def add_blockquote(doc: Document, lines: List[str]):
    tbl = doc.add_table(rows=1, cols=1)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    row = tbl.rows[0]
    set_row_cant_split(row)
    cell = row.cells[0]
    cell.width = Cm(16.0)
    set_cell_shading(cell, HEX_QUOTE_BG)
    set_cell_margins(cell, top=100, bottom=100, left=160, right=140)
    set_cell_borders(
        cell,
        top=('single', 4, 'FDE68A'),
        bottom=('single', 4, 'FDE68A'),
        right=('single', 4, 'FDE68A'),
        left=('single', 24, HEX_GOLD),
    )
    for idx, line in enumerate(lines):
        p = cell.paragraphs[0] if idx == 0 else cell.add_paragraph()
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(2 if idx < len(lines) - 1 else 0)
        p.paragraph_format.line_spacing = 1.3
        append_inline_runs(p, line, base_size=9.8, base_color=RGB_TEXT)

    spacer = doc.add_paragraph()
    spacer.paragraph_format.space_before = Pt(0)
    spacer.paragraph_format.space_after = Pt(6)


def add_scoring_formula_box(doc: Document, latex_line: str):
    """将单局综合计分公式渲染为带原生上下标的居中数学公式框（不留裸 LaTeX 源码）"""
    tbl = doc.add_table(rows=1, cols=1)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    row = tbl.rows[0]
    set_row_cant_split(row)
    cell = row.cells[0]
    cell.width = Cm(16.0)
    set_cell_shading(cell, HEX_ALT_ROW)
    set_cell_margins(cell, top=140, bottom=140, left=160, right=160)
    set_cell_borders(
        cell,
        top=('single', 6, HEX_BORDER),
        bottom=('single', 6, HEX_BORDER),
        left=('single', 6, HEX_BORDER),
        right=('single', 6, HEX_BORDER),
    )

    p = cell.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(4)

    def add_seg(txt: str, *, bold=False, sub=False, sup=False, color=RGB_NAVY):
        r = p.add_run(txt)
        set_run_font(r, latin_font=FONT_LATIN, east_asia=FONT_CN, size_pt=10.5, color=color, bold=bold)
        if sub:
            r.font.subscript = True
        if sup:
            r.font.superscript = True

    if 'Kills' in latex_line and 'Suicides' in latex_line:
        add_seg('单局原始分  =  ', bold=True)
        add_seg('3.0 × Kills  +  4.0 × [(N − Rank) / (N − 1)]')
        add_seg('1.5', sup=True)
        add_seg(' × k')
        add_seg('timeout', sub=True)
        add_seg('  +  2.0 × (T')
        add_seg('alive', sub=True)
        add_seg(' / T')
        add_seg('game', sub=True)
        add_seg(')  −  1.0 × Dead  −  1.5 × Suicides')
    else:
        clean = latex_line.strip('$').strip()
        add_seg(clean, bold=True)

    p_note = cell.add_paragraph()
    p_note.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_note.paragraph_format.space_before = Pt(2)
    p_note.paragraph_format.space_after = Pt(0)
    rn = p_note.add_run('（其中 k_timeout 正常局为 1.0、120s 超时平局为 0.5；Dead ∈ {0, 1}）')
    set_run_font(rn, size_pt=8.5, color=RGB_MUTED)

    spacer = doc.add_paragraph()
    spacer.paragraph_format.space_before = Pt(0)
    spacer.paragraph_format.space_after = Pt(6)


def parse_table_row(line: str) -> List[str]:
    stripped = line.strip()
    if stripped.startswith('|'):
        stripped = stripped[1:]
    if stripped.endswith('|'):
        stripped = stripped[:-1]
    return [c.strip() for c in stripped.split('|')]


def is_table_separator(line: str) -> bool:
    s = line.strip()
    if '|' not in s:
        return False
    cells = parse_table_row(s)
    return bool(cells) and all(re.fullmatch(r':?-{2,}:?', c) for c in cells)


def choose_table_widths(num_cols: int, headers: List[str]) -> List[Cm]:
    total = 16.0
    if num_cols == 2:
        return [Cm(4.2), Cm(11.8)]
    if num_cols == 3:
        if '精确' in ''.join(headers):
            return [Cm(3.2), Cm(3.8), Cm(9.0)]
        return [Cm(5.0), Cm(5.0), Cm(6.0)]
    if num_cols == 4:
        return [Cm(3.8), Cm(3.4), Cm(3.6), Cm(5.2)]
    w = total / max(1, num_cols)
    return [Cm(w)] * num_cols


def add_markdown_table(doc: Document, table_lines: List[str]):
    if len(table_lines) < 2:
        return
    headers = parse_table_row(table_lines[0])
    data_rows = []
    for raw in table_lines[1:]:
        if is_table_separator(raw):
            continue
        row_cells = parse_table_row(raw)
        while len(row_cells) < len(headers):
            row_cells.append('')
        data_rows.append(row_cells[:len(headers)])

    tbl = doc.add_table(rows=1 + len(data_rows), cols=len(headers))
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    widths = choose_table_widths(len(headers), headers)

    # 表头
    hrow = tbl.rows[0]
    set_row_header(hrow)
    set_row_cant_split(hrow)
    for c_idx, htext in enumerate(headers):
        cell = hrow.cells[c_idx]
        cell.width = widths[c_idx]
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        set_cell_shading(cell, HEX_NAVY)
        set_cell_margins(cell, top=95, bottom=95, left=110, right=110)
        set_cell_borders(
            cell,
            top=('single', 6, HEX_NAVY),
            bottom=('single', 10, HEX_GOLD),
            left=('single', 4, HEX_NAVY),
            right=('single', 4, HEX_NAVY),
        )
        cp = cell.paragraphs[0]
        cp.paragraph_format.space_before = Pt(0)
        cp.paragraph_format.space_after = Pt(0)
        append_inline_runs(cp, htext, base_size=9.5, base_color=RGB_WHITE, base_bold=True, code_size=9.0)

    # 数据行
    for r_idx, row_vals in enumerate(data_rows, start=1):
        row = tbl.rows[r_idx]
        set_row_cant_split(row)
        bg = 'FFFFFF' if r_idx % 2 == 1 else HEX_ALT_ROW
        for c_idx, val in enumerate(row_vals):
            cell = row.cells[c_idx]
            cell.width = widths[c_idx]
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            set_cell_shading(cell, bg)
            set_cell_margins(cell, top=85, bottom=85, left=110, right=110)
            set_cell_borders(
                cell,
                top=('single', 4, HEX_BORDER),
                bottom=('single', 4, HEX_BORDER),
                left=('single', 4, HEX_BORDER),
                right=('single', 4, HEX_BORDER),
            )
            cp = cell.paragraphs[0]
            cp.paragraph_format.space_before = Pt(0)
            cp.paragraph_format.space_after = Pt(0)
            cp.paragraph_format.line_spacing = 1.25
            append_inline_runs(cp, val, base_size=9.2, base_color=RGB_TEXT, code_size=8.7)

    spacer = doc.add_paragraph()
    spacer.paragraph_format.space_before = Pt(0)
    spacer.paragraph_format.space_after = Pt(6)


def add_code_block(doc: Document, lang: str, lines: List[str], chapter_num: str):
    """用连续同底色带边框段落渲染代码块，支持长代码跨页不断裂且保持原文完整可复制"""
    lang_clean = (lang or '').strip().lower()
    if lang_clean == 'javascript' or lang_clean == 'js':
        label = 'JavaScript 代码 / 数据结构'
    elif lang_clean == 'text' and chapter_num == '04':
        label = '官方初始提示词模板（可直接整段复制发给 AI 生成 v0 代码）'
    elif lang_clean == 'text':
        label = '可直接复制发给 AI 的转写提示词'
    else:
        label = lang_clean.upper() if lang_clean else '代码 / 模板'

    p_lbl = doc.add_paragraph()
    p_lbl.paragraph_format.space_before = Pt(6)
    p_lbl.paragraph_format.space_after = Pt(2)
    p_lbl.paragraph_format.keep_with_next = True
    rl = p_lbl.add_run(f'▸ {label}')
    set_run_font(rl, size_pt=8.8, color=RGB_BLUE, bold=True)

    if not lines:
        lines = ['']

    total = len(lines)
    for idx, raw_line in enumerate(lines):
        p = doc.add_paragraph()
        p.paragraph_format.left_indent = Cm(0.25)
        p.paragraph_format.right_indent = Cm(0.25)
        p.paragraph_format.space_before = Pt(4 if idx == 0 else 0)
        p.paragraph_format.space_after = Pt(4 if idx == total - 1 else 0)
        p.paragraph_format.line_spacing = 1.15
        set_paragraph_shading(p, HEX_CODE_BG)
        set_paragraph_borders(
            p,
            top=(6, HEX_BORDER, 4) if idx == 0 else None,
            bottom=(6, HEX_BORDER, 4) if idx == total - 1 else None,
            left=(24, HEX_BLUE, 8),
            right=(6, HEX_BORDER, 6),
        )

        # 保留前导空格缩进（用不间断空格防止 Word 吞掉行首空格）
        if raw_line == '':
            display = '\u00A0'
        else:
            lead_len = len(raw_line) - len(raw_line.lstrip(' '))
            display = ('\u00A0' * lead_len) + raw_line[lead_len:]
        r = p.add_run(display)
        set_run_font(r, latin_font=FONT_CODE, east_asia=FONT_CN, size_pt=8.5, color=RGB_CODE)

    spacer = doc.add_paragraph()
    spacer.paragraph_format.space_before = Pt(0)
    spacer.paragraph_format.space_after = Pt(6)


def add_list_item(doc: Document, kind: str, marker: str, text: str, level: int):
    p = doc.add_paragraph()
    left_cm = 0.65 + level * 0.55
    p.paragraph_format.left_indent = Cm(left_cm)
    p.paragraph_format.first_line_indent = Cm(-0.42)
    p.paragraph_format.space_before = Pt(1.5 if level > 0 else 2.5)
    p.paragraph_format.space_after = Pt(2.5)
    p.paragraph_format.line_spacing = 1.32

    if kind == 'ol':
        prefix = f'{marker} '
        r_pre = p.add_run(prefix)
        set_run_font(r_pre, size_pt=10.2, color=RGB_NAVY, bold=True)
    else:
        bullet = '• ' if level == 0 else ('▪ ' if level == 1 else '◦ ')
        r_pre = p.add_run(bullet)
        set_run_font(r_pre, size_pt=10.2, color=RGB_GOLD if level == 0 else RGB_BLUE, bold=True)

    append_inline_runs(p, text, base_size=10.2, base_color=RGB_TEXT)


def add_body_paragraph(doc: Document, text: str):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(2)
    p.paragraph_format.space_after = Pt(5)
    p.paragraph_format.line_spacing = 1.35
    append_inline_runs(p, text, base_size=10.3, base_color=RGB_TEXT)


# ────────────────────────── Markdown 章节解析器 ──────────────────────────

OL_RE = re.compile(r'^(?P<indent>\s*)(?P<num>\d+\.)\s+(?P<body>.+)$')
UL_RE = re.compile(r'^(?P<indent>\s*)[-*]\s+(?P<body>.+)$')


def render_chapter_markdown(doc: Document, ch: dict):
    add_chapter_banner(doc, ch)
    lines = ch['file'].read_text(encoding='utf-8').splitlines()
    n = len(lines)
    i = 0
    skipped_top_h1 = False

    while i < n:
        line = lines[i]
        stripped = line.strip()

        # 空行 / 水平分隔线
        if not stripped or re.fullmatch(r'-{3,}', stripped):
            i += 1
            continue

        # 跳过原文档顶行 `# 标题`（已由 CHAPTER 横幅替代）
        if not skipped_top_h1 and stripped.startswith('# ') and not stripped.startswith('## '):
            skipped_top_h1 = True
            i += 1
            continue

        # 围栏代码块
        if stripped.startswith('```'):
            lang = stripped[3:].strip()
            code_lines = []
            i += 1
            while i < n and not lines[i].strip().startswith('```'):
                code_lines.append(lines[i])
                i += 1
            if i < n and lines[i].strip().startswith('```'):
                i += 1
            add_code_block(doc, lang, code_lines, ch['num'])
            continue

        # 数学公式块 $$...$$
        if stripped.startswith('$$'):
            if stripped.endswith('$$') and len(stripped) > 4:
                add_scoring_formula_box(doc, stripped)
                i += 1
                continue
            formula_parts = [stripped]
            i += 1
            while i < n:
                formula_parts.append(lines[i].strip())
                if lines[i].strip().endswith('$$'):
                    i += 1
                    break
                i += 1
            add_scoring_formula_box(doc, ' '.join(formula_parts))
            continue

        # 标题
        if stripped.startswith('## '):
            add_heading_2(doc, stripped[3:].strip())
            i += 1
            continue
        if stripped.startswith('### '):
            add_heading_3(doc, stripped[4:].strip())
            i += 1
            continue

        # 引用块 >
        if stripped.startswith('>'):
            q_lines = []
            while i < n and lines[i].strip().startswith('>'):
                content = re.sub(r'^>\s?', '', lines[i].strip())
                if content:
                    q_lines.append(content)
                i += 1
            if q_lines:
                add_blockquote(doc, q_lines)
            continue

        # Markdown 表格
        if stripped.startswith('|') and i + 1 < n and is_table_separator(lines[i + 1]):
            t_lines = []
            while i < n and lines[i].strip().startswith('|'):
                t_lines.append(lines[i])
                i += 1
            add_markdown_table(doc, t_lines)
            continue

        # 有序列表
        m_ol = OL_RE.match(line)
        if m_ol:
            indent = len(m_ol.group('indent').replace('\t', '  '))
            level = 0 if indent < 2 else (1 if indent < 5 else 2)
            add_list_item(doc, 'ol', m_ol.group('num'), m_ol.group('body').strip(), level)
            i += 1
            continue

        # 无序列表
        m_ul = UL_RE.match(line)
        if m_ul:
            indent = len(m_ul.group('indent').replace('\t', '  '))
            level = 0 if indent < 2 else (1 if indent < 5 else 2)
            add_list_item(doc, 'ul', '-', m_ul.group('body').strip(), level)
            i += 1
            continue

        # 普通段落（合并连续的非特殊文本行）
        para_parts = [stripped]
        i += 1
        while i < n:
            nxt = lines[i]
            ns = nxt.strip()
            if (
                not ns
                or re.fullmatch(r'-{3,}', ns)
                or ns.startswith(('#', '>', '```', '$$', '|'))
                or OL_RE.match(nxt)
                or UL_RE.match(nxt)
            ):
                break
            para_parts.append(ns)
            i += 1
        add_body_paragraph(doc, ' '.join(para_parts))


# ────────────────────────── 主入口 ──────────────────────────

def build_docx(output_path: Path = OUTPUT_PATH) -> Path:
    for ch in CHAPTERS:
        if not ch['file'].exists():
            raise FileNotFoundError(f'缺少规则源文件：{ch["file"]}')

    doc = Document()
    configure_document(doc)
    build_cover_page(doc)
    build_toc_page(doc)

    for idx, ch in enumerate(CHAPTERS):
        if idx > 0:
            doc.add_page_break()
        render_chapter_markdown(doc, ch)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(output_path))
    return output_path


if __name__ == '__main__':
    out = build_docx()
    size_kb = out.stat().st_size / 1024.0
    print(f'[OK] Generated: {out} ({size_kb:.1f} KB)')
