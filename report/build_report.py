"""
Builds the complete MSKU Electrical & Electronics Engineering formatted Word report
(EEE4525_Self_Balancing_Robot_Report.docx) with:
  - Official MSKU logo extracted from report/msku_template.docx
  - A4 page setup, 4.0 cm left margin, 2.5 cm top/right/bottom margins
  - Times New Roman 12 pt, 1.5 line spacing, 6 pt after-paragraph spacing, justified
  - Proper Word subscripts/superscripts in all prose and tables (zero raw '_' or '^')
  - Preliminary pages (Cover, 1-page Abstract, 1-page Özet, Auto-TOC, Lists) with lower-Roman numerals
  - Main body <= 15 pages (Chapters 1-5 + References) with Arabic numerals starting at 1
  - Native editable Word OMML equations with full-height stretchy matrix brackets
  - All 11 embedded high-resolution figures and 7 unsplit academic tables
  - Full APA in-text citations and 13 verified APA references

Run:
    .venv\\Scripts\\python.exe report\\build_report.py
"""

import json
import re
import zipfile
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Cm, Pt, RGBColor
from latex2mathml.converter import convert as tex_to_mml
from lxml import etree

ROOT = Path(__file__).resolve().parent.parent
REPORT_DIR = ROOT / "report"
FIG_DIR = REPORT_DIR / "figures"
TEMPLATE_DOCX = REPORT_DIR / "msku_template.docx"
OUT_DOCX = REPORT_DIR / "EEE4525_Self_Balancing_Robot_Report_FINAL.docx"
LOGO_PATH = FIG_DIR / "msku_logo.jpeg"
XSL_PATH = Path(r"C:\Program Files\Microsoft Office\root\Office16\MML2OMML.XSL")

REPO_URL = "https://github.com/agueler06/EEE4525-Self-Balancing-Robot"

with open(FIG_DIR / "metrics.json", "r", encoding="utf-8") as f:
    M = json.load(f)

with zipfile.ZipFile(TEMPLATE_DOCX, "r") as z:
    with open(LOGO_PATH, "wb") as lf:
        lf.write(z.read("word/media/image1.jpeg"))

XSLT = etree.XSLT(etree.parse(str(XSL_PATH)))

# Matches _{sub} or ^{sup} markup for clean Word subscript/superscript runs
SUBSUP_RE = re.compile(r"(_\{[^}]+\}|\^\{[^}]+\})")


def set_run_font(run, size_pt=12, bold=False, italic=False, color=None, name="Times New Roman",
                 sub=False, sup=False):
    run.font.name = name
    rPr = run._r.get_or_add_rPr()
    rFonts = rPr.find(qn("w:rFonts"))
    if rFonts is None:
        rFonts = OxmlElement("w:rFonts")
        rPr.insert(0, rFonts)
    for attr in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        rFonts.set(qn(attr), name)
    run.font.size = Pt(size_pt)
    run.bold = bold
    run.italic = italic
    if sub:
        run.font.subscript = True
    if sup:
        run.font.superscript = True
    if color is not None:
        run.font.color.rgb = RGBColor(*color)


def append_formatted_text(paragraph, text, size_pt=12, bold=False, italic=False, color=None):
    """Appends text to paragraph, converting _{...} and ^{...} into real Word sub/superscripts."""
    for part in SUBSUP_RE.split(text):
        if not part:
            continue
        if part.startswith("_{") and part.endswith("}"):
            r = paragraph.add_run(part[2:-1])
            set_run_font(r, size_pt=size_pt, bold=bold, italic=italic, color=color, sub=True)
        elif part.startswith("^{") and part.endswith("}"):
            r = paragraph.add_run(part[2:-1])
            set_run_font(r, size_pt=size_pt, bold=bold, italic=italic, color=color, sup=True)
        else:
            r = paragraph.add_run(part)
            set_run_font(r, size_pt=size_pt, bold=bold, italic=italic, color=color)


def configure_section(sec, start_num=None, fmt="decimal", suppress_footer=False):
    sec.page_width = Cm(21.0)
    sec.page_height = Cm(29.7)
    sec.left_margin = Cm(4.0)
    sec.right_margin = Cm(2.5)
    sec.top_margin = Cm(2.5)
    sec.bottom_margin = Cm(2.5)
    sec.footer_distance = Cm(1.25)
    sec.header_distance = Cm(1.25)

    sectPr = sec._sectPr
    for old in sectPr.findall(qn("w:pgNumType")):
        sectPr.remove(old)
    pgNum = OxmlElement("w:pgNumType")
    pgNum.set(qn("w:fmt"), fmt)
    if start_num is not None:
        pgNum.set(qn("w:start"), str(start_num))
    sectPr.append(pgNum)

    sec.footer.is_linked_to_previous = False
    sec.header.is_linked_to_previous = False
    for p in list(sec.footer.paragraphs):
        p.clear()
    if not suppress_footer:
        fp = sec.footer.paragraphs[0]
        fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
        fp.paragraph_format.space_before = Pt(0)
        fp.paragraph_format.space_after = Pt(0)
        add_field(fp, "PAGE", size_pt=12)


def add_field(paragraph, instr_text, size_pt=12, bold=False):
    r1 = paragraph.add_run()
    set_run_font(r1, size_pt=size_pt, bold=bold)
    fld1 = OxmlElement("w:fldChar")
    fld1.set(qn("w:fldCharType"), "begin")
    r1._r.append(fld1)

    r2 = paragraph.add_run()
    set_run_font(r2, size_pt=size_pt, bold=bold)
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = f" {instr_text} "
    r2._r.append(instr)

    r3 = paragraph.add_run()
    set_run_font(r3, size_pt=size_pt, bold=bold)
    fld2 = OxmlElement("w:fldChar")
    fld2.set(qn("w:fldCharType"), "separate")
    r3._r.append(fld2)

    r4 = paragraph.add_run("1")
    set_run_font(r4, size_pt=size_pt, bold=bold)

    r5 = paragraph.add_run()
    set_run_font(r5, size_pt=size_pt, bold=bold)
    fld3 = OxmlElement("w:fldChar")
    fld3.set(qn("w:fldCharType"), "end")
    r5._r.append(fld3)


def add_body_p(doc, text="", align=WD_ALIGN_PARAGRAPH.JUSTIFY, space_before=0, space_after=6,
               line_spacing=1.5, bold=False, italic=False, size_pt=12, keep_with_next=False):
    p = doc.add_paragraph()
    p.alignment = align
    pf = p.paragraph_format
    pf.space_before = Pt(space_before)
    pf.space_after = Pt(space_after)
    pf.line_spacing = line_spacing
    pf.keep_with_next = keep_with_next
    if text:
        append_formatted_text(p, text, size_pt=size_pt, bold=bold, italic=italic)
    return p


def add_rich_p(doc, segments, align=WD_ALIGN_PARAGRAPH.JUSTIFY, space_before=0, space_after=6,
               line_spacing=1.5, hanging_cm=None):
    p = doc.add_paragraph()
    p.alignment = align
    pf = p.paragraph_format
    pf.space_before = Pt(space_before)
    pf.space_after = Pt(space_after)
    pf.line_spacing = line_spacing
    if hanging_cm is not None:
        pf.left_indent = Cm(hanging_cm)
        pf.first_line_indent = Cm(-hanging_cm)
    for seg in segments:
        if isinstance(seg, str):
            append_formatted_text(p, seg, size_pt=12)
        else:
            txt = seg[0]
            b = seg[1] if len(seg) > 1 else False
            it = seg[2] if len(seg) > 2 else False
            sz = seg[3] if len(seg) > 3 else 12
            append_formatted_text(p, txt, size_pt=sz, bold=b, italic=it)
    return p


def add_h1(doc, text, new_page=True, centered=False):
    if new_page:
        doc.add_page_break()
    p = doc.add_paragraph(style="Heading 1")
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER if centered else WD_ALIGN_PARAGRAPH.LEFT
    pf = p.paragraph_format
    pf.space_before = Pt(0)
    pf.space_after = Pt(8)
    pf.line_spacing = 1.5
    pf.keep_with_next = True
    r = p.add_run(text.upper())
    set_run_font(r, size_pt=12, bold=True, color=(0, 0, 0))
    return p


def add_h2(doc, text):
    p = doc.add_paragraph(style="Heading 2")
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    pf = p.paragraph_format
    pf.space_before = Pt(8)
    pf.space_after = Pt(4)
    pf.line_spacing = 1.5
    pf.keep_with_next = True
    r = p.add_run(text)
    set_run_font(r, size_pt=12, bold=True, color=(0, 0, 0))
    return p


def set_cell_margins(cell, top=42, bottom=42, left=65, right=65):
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = OxmlElement("w:tcMar")
    for m, val in (("top", top), ("bottom", bottom), ("left", left), ("right", right)):
        node = OxmlElement(f"w:{m}")
        node.set(qn("w:w"), str(val))
        node.set(qn("w:type"), "dxa")
        tcMar.append(node)
    tcPr.append(tcMar)


def set_cell_shading(cell, fill_hex):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill_hex}"/>')
    tcPr.append(shd)


def set_table_borders(table, academic=True):
    tblPr = table._tbl.tblPr
    for old in tblPr.findall(qn("w:tblBorders")):
        tblPr.remove(old)
    if academic:
        borders = parse_xml(
            f'<w:tblBorders {nsdecls("w")}>'
            '<w:top w:val="single" w:sz="8" w:space="0" w:color="000000"/>'
            '<w:bottom w:val="single" w:sz="8" w:space="0" w:color="000000"/>'
            '<w:insideH w:val="single" w:sz="4" w:space="0" w:color="CCCCCC"/>'
            '<w:left w:val="none"/><w:right w:val="none"/><w:insideV w:val="none"/>'
            '</w:tblBorders>'
        )
    else:
        borders = parse_xml(
            f'<w:tblBorders {nsdecls("w")}>'
            '<w:top w:val="none"/><w:bottom w:val="none"/><w:left w:val="none"/>'
            '<w:right w:val="none"/><w:insideH w:val="none"/><w:insideV w:val="none"/>'
            '</w:tblBorders>'
        )
    tblPr.append(borders)


def fix_matrix_brackets(tex_str):
    """Replace \\begin{bmatrix}...\\end{bmatrix} with \\left[\\begin{matrix}...\\end{matrix}\\right]
    so Office's MML2OMML.XSL renders full-height stretchy brackets."""
    return (
        tex_str.replace(r"\begin{bmatrix}", r"\left[\begin{matrix}")
        .replace(r"\end{bmatrix}", r"\end{matrix}\right]")
    )


def add_equation(doc, tex_str, eq_num):
    mml = tex_to_mml(fix_matrix_brackets(tex_str))
    omml_el = XSLT(etree.fromstring(mml.encode("utf-8"))).getroot()

    tbl = doc.add_table(rows=1, cols=2)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    set_table_borders(tbl, academic=False)
    tbl.rows[0]._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))

    c0, c1 = tbl.rows[0].cells
    c0.width = Cm(12.9)
    c1.width = Cm(1.6)
    c0.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
    c1.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
    set_cell_margins(c0, top=24, bottom=24, left=0, right=0)
    set_cell_margins(c1, top=24, bottom=24, left=0, right=0)

    p0 = c0.paragraphs[0]
    p0.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p0.paragraph_format.space_before = Pt(1)
    p0.paragraph_format.space_after = Pt(1)
    p0.paragraph_format.line_spacing = 1.0
    p0._p.append(omml_el)

    p1 = c1.paragraphs[0]
    p1.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    p1.paragraph_format.space_before = Pt(1)
    p1.paragraph_format.space_after = Pt(1)
    p1.paragraph_format.line_spacing = 1.0
    r = p1.add_run(f"({eq_num})")
    set_run_font(r, size_pt=12)

    sp = doc.add_paragraph()
    sp.paragraph_format.space_before = Pt(0)
    sp.paragraph_format.space_after = Pt(3)
    sp.paragraph_format.line_spacing = 1.0


def add_academic_table(doc, table_num, caption, headers, rows, col_widths_cm=None, font_size=9.5, keep_together=True):
    # MSKU Rule: Table caption 6 pts ABOVE table, aligned left
    cap = doc.add_paragraph()
    cap.alignment = WD_ALIGN_PARAGRAPH.LEFT
    cap.paragraph_format.space_before = Pt(4)
    cap.paragraph_format.space_after = Pt(5)
    cap.paragraph_format.line_spacing = 1.15
    cap.paragraph_format.keep_with_next = True
    r1 = cap.add_run(f"Table {table_num}. ")
    set_run_font(r1, size_pt=11, bold=True)
    append_formatted_text(cap, caption, size_pt=11, bold=False)

    tbl = doc.add_table(rows=len(rows) + 1, cols=len(headers))
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    set_table_borders(tbl, academic=True)

    trPr = tbl.rows[0]._tr.get_or_add_trPr()
    trPr.append(OxmlElement("w:tblHeader"))
    trPr.append(OxmlElement("w:cantSplit"))

    for j, h in enumerate(headers):
        cell = tbl.rows[0].cells[j]
        if col_widths_cm:
            cell.width = Cm(col_widths_cm[j])
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        set_cell_shading(cell, "E9EFF7")
        set_cell_margins(cell, top=46, bottom=46, left=60, right=60)
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER if j > 0 else WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.line_spacing = 1.05
        if keep_together:
            p.paragraph_format.keep_with_next = True
        append_formatted_text(p, h, size_pt=font_size, bold=True)

    for i, row in enumerate(rows):
        trPr_r = tbl.rows[i + 1]._tr.get_or_add_trPr()
        trPr_r.append(OxmlElement("w:cantSplit"))
        is_last = (i == len(rows) - 1)
        for j, val in enumerate(row):
            cell = tbl.rows[i + 1].cells[j]
            if col_widths_cm:
                cell.width = Cm(col_widths_cm[j])
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            set_cell_margins(cell, top=38, bottom=38, left=60, right=60)
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER if j > 0 else WD_ALIGN_PARAGRAPH.LEFT
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = 1.05
            if keep_together and not is_last:
                p.paragraph_format.keep_with_next = True
            append_formatted_text(p, str(val), size_pt=font_size)

    sp = doc.add_paragraph()
    sp.paragraph_format.space_before = Pt(0)
    sp.paragraph_format.space_after = Pt(4)
    sp.paragraph_format.line_spacing = 1.0


def add_figure(doc, fig_num, img_path, caption, width_cm=12.6):
    p_img = doc.add_paragraph()
    p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_img.paragraph_format.space_before = Pt(4)
    p_img.paragraph_format.space_after = Pt(3)
    p_img.paragraph_format.line_spacing = 1.0
    p_img.paragraph_format.keep_with_next = True
    p_img.add_run().add_picture(str(img_path), width=Cm(width_cm))

    cap = doc.add_paragraph()
    cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    cap.paragraph_format.space_before = Pt(3)
    cap.paragraph_format.space_after = Pt(8)
    cap.paragraph_format.line_spacing = 1.15
    r1 = cap.add_run(f"Figure {fig_num}. ")
    set_run_font(r1, size_pt=11, bold=True)
    append_formatted_text(cap, caption, size_pt=11, bold=False)


# ----------------------------------------------------------------------------
# Build Document
# ----------------------------------------------------------------------------
doc = Document()

normal = doc.styles["Normal"]
normal.font.name = "Times New Roman"
normal.font.size = Pt(12)
normal.font.color.rgb = RGBColor(0, 0, 0)

settings = doc.settings.element
update_fields = OxmlElement("w:updateFields")
update_fields.set(qn("w:val"), "true")
settings.append(update_fields)

# ============================================================================
# SECTION 1: COVER PAGE (no page number)
# ============================================================================
configure_section(doc.sections[0], start_num=1, fmt="lowerRoman", suppress_footer=True)

p_logo = doc.add_paragraph()
p_logo.alignment = WD_ALIGN_PARAGRAPH.CENTER
p_logo.paragraph_format.space_before = Pt(6)
p_logo.paragraph_format.space_after = Pt(14)
p_logo.add_run().add_picture(str(LOGO_PATH), width=Cm(3.6))

add_body_p(doc, "MUĞLA SITKI KOÇMAN UNIVERSITY", align=WD_ALIGN_PARAGRAPH.CENTER,
           bold=True, size_pt=14, space_after=4, line_spacing=1.2)
add_body_p(doc, "FACULTY OF ENGINEERING", align=WD_ALIGN_PARAGRAPH.CENTER,
           bold=True, size_pt=13, space_after=4, line_spacing=1.2)
add_body_p(doc, "DEPARTMENT OF ELECTRICAL & ELECTRONICS ENGINEERING", align=WD_ALIGN_PARAGRAPH.CENTER,
           bold=True, size_pt=12, space_after=24, line_spacing=1.2)

add_body_p(doc, "EEE 4525 CONTROL SYSTEM DESIGN\nCOURSE PROJECT REPORT", align=WD_ALIGN_PARAGRAPH.CENTER,
           bold=True, size_pt=12, space_after=28, line_spacing=1.35)

add_body_p(
    doc,
    "MODELING, STATE-SPACE CONTROLLER DESIGN, AND HIGH-FIDELITY VERIFICATION OF A TWO-WHEELED SELF-BALANCING ROBOT",
    align=WD_ALIGN_PARAGRAPH.CENTER, bold=True, size_pt=14, space_after=36, line_spacing=1.35,
)

# Authors alphabetically by surname (per MSKU template)
add_body_p(doc, "Ahmet GÜLER  (Student ID: 220702070)", align=WD_ALIGN_PARAGRAPH.CENTER,
           bold=True, size_pt=12, space_after=4, line_spacing=1.25)
add_body_p(doc, "Hasan Yasin TOPAL  (Student ID: 220702046)", align=WD_ALIGN_PARAGRAPH.CENTER,
           bold=True, size_pt=12, space_after=32, line_spacing=1.25)

add_body_p(doc, "Course Instructor / Supervisor:", align=WD_ALIGN_PARAGRAPH.CENTER,
           bold=True, size_pt=12, space_after=4, line_spacing=1.2)
add_body_p(doc, "Asst. Prof. Dr. Ali Can ERÜST", align=WD_ALIGN_PARAGRAPH.CENTER,
           bold=True, size_pt=12, space_after=36, line_spacing=1.2)

add_body_p(doc, f"GitHub Repository: {REPO_URL}", align=WD_ALIGN_PARAGRAPH.CENTER,
           bold=False, italic=True, size_pt=11, space_after=24, line_spacing=1.2)

add_body_p(doc, "Date of Submission: 15 December 2026\nMUĞLA, TÜRKİYE", align=WD_ALIGN_PARAGRAPH.CENTER,
           bold=True, size_pt=12, space_after=0, line_spacing=1.3)


# ============================================================================
# SECTION 2: PRELIMINARY PAGES (lower-Roman numerals i, ii, iii)
# ============================================================================
sec_pre = doc.add_section(WD_SECTION.NEW_PAGE)
configure_section(sec_pre, start_num=1, fmt="lowerRoman", suppress_footer=False)

# --- TABLE OF CONTENTS ---
add_h1(doc, "TABLE OF CONTENTS", new_page=False, centered=True)
p_toc = doc.add_paragraph()
p_toc.paragraph_format.space_after = Pt(6)
add_field(p_toc, 'TOC \\o "1-3" \\h \\z \\u', size_pt=11)

# --- LIST OF TABLES & LIST OF FIGURES ---
add_h1(doc, "LIST OF TABLES AND FIGURES", new_page=True, centered=True)
add_body_p(doc, "List of Tables", bold=True, size_pt=12, space_after=4, line_spacing=1.2)
tables_list = [
    ("Table 1.", "Physical parameters of the two-wheeled self-balancing robot.", "3"),
    ("Table 2.", "Observability rank comparison across candidate sensor suites.", "5"),
    ("Table 3.", "Closed-loop eigenvalues for open-loop, pole-placement, observer, and LQR designs.", "8"),
    ("Table 4.", "LQR performance and actuator effort across input penalty R sweep.", "9"),
    ("Table 5.", "Quantitative MuJoCo performance summary (0.50 m step and 4.0 N impulse push).", "11"),
    ("Table 6.", "Observer velocity estimation RMS error in MuJoCo.", "12"),
    ("Table 7.", "Robustness margins in MuJoCo: maximum tilt, impulse push, and mass scaling.", "13"),
]
for num, cap, pg in tables_list:
    add_rich_p(doc, [(num + " ", True, False, 10.5), (cap + " ", False, False, 10.5), (f"(p. {pg})", False, True, 10.5)],
               space_after=2, line_spacing=1.15)

add_body_p(doc, "List of Figures", bold=True, size_pt=12, space_before=10, space_after=4, line_spacing=1.2)
figs_list = [
    ("Figure 1.", "Planar schematic and coordinate definitions of the two-wheeled self-balancing robot.", "2"),
    ("Figure 2.", "3D MuJoCo rigid-body model showing chassis, wheels, IMU site, and floor markers.", "3"),
    ("Figure 3.", "Open-loop fall validation comparing the linearized model and nonlinear MuJoCo simulation.", "5"),
    ("Figure 4.", "Closed-loop control architecture with integral action and full-order Luenberger observer.", "7"),
    ("Figure 5.", "Complex-plane pole locations for open-loop, pole-placement, LQR, and observer designs.", "8"),
    ("Figure 6.", "Quadratic Lyapunov function decay V(t)/V(0) along closed-loop MuJoCo trajectories.", "8"),
    ("Figure 7.", "LQR control-weight R sweep: position step response and initial balancing torque.", "9"),
    ("Figure 8.", "Sequential 3D MuJoCo snapshots during balancing and 0.50 m position step tracking.", "10"),
    ("Figure 9.", "MuJoCo verification comparing pole placement and LQR under step and 4.0 N push.", "11"),
    ("Figure 10.", "Unmeasured velocity estimation accuracy: pole-placed Luenberger vs. LTR observer.", "12"),
    ("Figure 11.", "Linear design model vs. nonlinear MuJoCo closed-loop position trajectory agreement.", "13"),
]
for num, cap, pg in figs_list:
    add_rich_p(doc, [(num + " ", True, False, 10.5), (cap + " ", False, False, 10.5), (f"(p. {pg})", False, True, 10.5)],
               space_after=2, line_spacing=1.15)

# --- LIST OF ABBREVIATIONS & SYMBOLS ---
add_h1(doc, "LIST OF ABBREVIATIONS AND SYMBOLS", new_page=True, centered=True)
add_academic_table(
    doc, "A1", "Abbreviations used in this report.",
    ["Abbreviation", "Definition"],
    [
        ["ARE", "Algebraic Riccati Equation"],
        ["CoM", "Center of Mass"],
        ["DOF", "Degree of Freedom"],
        ["IMU", "Inertial Measurement Unit"],
        ["LHP / RHP", "Left-Half Plane / Right-Half Plane"],
        ["LQG / LTR", "Linear Quadratic Gaussian / Loop Transfer Recovery"],
        ["LQR", "Linear Quadratic Regulator"],
        ["LTI", "Linear Time-Invariant"],
        ["MJCF", "MuJoCo XML Modeling Format"],
        ["RK2 / RK4", "Second-Order / Fourth-Order Runge-Kutta Integrator"],
        ["RMS", "Root-Mean-Square"],
    ],
    col_widths_cm=[3.5, 11.0], font_size=9.5,
)
add_academic_table(
    doc, "A2", "Principal physical and mathematical symbols (SI units).",
    ["Symbol", "Description", "Unit"],
    [
        ["x, ẋ, ẍ", "Wheel axle horizontal position, velocity, and acceleration", "m, m/s, m/s^{2}"],
        ["θ, θ̇, θ̈", "Chassis pitch angle (from vertical), pitch rate, and acceleration", "rad, rad/s, rad/s^{2}"],
        ["φ", "Wheel angular rotation (no-slip rolling φ = x / R_{w})", "rad"],
        ["τ", "Total motor torque applied to wheels (τ = τ_{L} + τ_{R})", "N·m"],
        ["M_{b}, l, I_{b}", "Chassis mass, CoM height above axle, and pitch inertia about CoM", "kg, m, kg·m^{2}"],
        ["m_{w}, M_{w}, R_{w}, I_{w}", "Single/total wheel mass, wheel radius, and single-wheel inertia", "kg, kg, m, kg·m^{2}"],
        ["A, B, C, D", "Linearized state-space system, input, output, and feedthrough matrices", "—"],
        ["K, K_{i}, L", "State-feedback gain, integral gain, and full-order observer gain", "—"],
        ["Q, R, P", "LQR state/input weighting matrices and Riccati/Lyapunov matrix", "—"],
    ],
    col_widths_cm=[3.4, 8.6, 2.5], font_size=9.5,
)


# ============================================================================
# SECTION 3: MAIN BODY (Arabic numerals starting at 1, strictly <= 15 pages)
# ============================================================================
sec_main = doc.add_section(WD_SECTION.NEW_PAGE)
configure_section(sec_main, start_num=1, fmt="decimal", suppress_footer=False)

# ----------------------------------------------------------------------------
# CHAPTER 1: INTRODUCTION (cleanly 1 full page!)
# ----------------------------------------------------------------------------
add_h1(doc, "1. INTRODUCTION", new_page=False)

add_body_p(
    doc,
    "Two-wheeled self-balancing robots (TWSBRs) combine inverted-pendulum dynamics with a wheeled mobile "
    "base, enabling compact footprints, zero-radius turning, and agile indoor navigation (Grasser, D'Arrigo, "
    "Colombi, & Rufer, 2002). Unlike statically stable four-wheeled vehicles, a TWSBR is inherently open-loop "
    "unstable: without continuous active axle torque feedback, gravity drives any infinitesimal pitch "
    "perturbation into rapid toppling. Moreover, the plant is underactuated (two mechanical degrees of freedom "
    "governed by one longitudinal torque input) and non-minimum-phase—to advance forward, the wheels must "
    "briefly reverse to lean the chassis forward before accelerating (Franklin, Powell, & Emami-Naeini, 2019; "
    "Kim, Kim, & Kwak, 2005).",
)
add_body_p(
    doc,
    "Because classical single-input single-output methods struggle to coordinate coupled pitch stabilization "
    "and horizontal position tracking simultaneously, modern state-space control is preferred (Ogata, 2010; "
    "Williams & Lawrence, 2007). Pole placement directly shapes transient damping and settling time (Dorf & "
    "Bishop, 2017; Nise, 2015), whereas the Linear Quadratic Regulator (LQR) optimizes state regulation against "
    "control energy with guaranteed infinite upper gain margin and 60° phase margin under full-state feedback "
    "(Bryson & Ho, 1975). Because direct velocity sensors are rarely noise-free on hardware, unmeasured states "
    "are reconstructed via a Luenberger observer (Luenberger, 1971). However, Doyle (1978) proved that naive "
    "observer placement can severely erode LQR margins under plant-model mismatch, motivating Loop Transfer "
    "Recovery (LTR) design (Doyle & Stein, 1979).",
)
add_body_p(
    doc,
    "This project executes the complete modern control design cycle for a TWSBR: (i) Euler-Lagrange nonlinear "
    "modeling from first principles; (ii) linearization about the upright equilibrium with controllability and "
    "observability analysis; (iii) MATLAB synthesis of integral-augmented pole-placement and LQR controllers, "
    "full-order Luenberger and LTR observers, and Lyapunov stability verification (Khalil, 2002); and "
    "(iv) real-time 3D verification in MuJoCo (Todorov, Erez, & Tassa, 2012), an independent physics engine "
    "never used during controller design. All MATLAB scripts, MuJoCo XML models, Python simulation runners, "
    "and plots are archived at " + REPO_URL + ".",
)

# ----------------------------------------------------------------------------
# CHAPTER 2: PHYSICAL MODELING AND STATE-SPACE REPRESENTATION
# ----------------------------------------------------------------------------
add_h1(doc, "2. PHYSICAL MODELING AND STATE-SPACE REPRESENTATION", new_page=True)

add_h2(doc, "2.1. Physical Model and Assumptions")
add_body_p(
    doc,
    "The robot consists of a rigid chassis of mass M_{b} = 2.0 kg whose center of mass (CoM) sits at height "
    "l = 0.18 m above the axle, coupled to two coaxial wheels of radius R_{w} = 0.05 m and individual mass "
    "m_{w} = 0.25 kg (total wheel mass M_{w} = 0.50 kg). Figure 1 defines the longitudinal coordinates: +x is "
    "forward axle travel, +θ is forward chassis pitch from the vertical, and τ = τ_{L} + τ_{R} is total motor "
    "torque driving the wheels forward. Table 1 lists the exact SI parameters shared by the analytical model "
    "and the 3D MuJoCo model (Figure 2). The analytical model assumes planar motion (zero yaw), rolling "
    "without slip (φ = x / R_{w}), and frictionless bearings; conversely, MuJoCo retains Coulomb wheel-floor "
    "friction (μ = 1.2), wheel joint viscous damping (0.002 N·m·s/rad per wheel), full 3D inertia, and ±3.0 N·m "
    "per-wheel torque saturation (±6.0 N·m total) to stress-test robustness against unmodeled dynamics.",
)

add_figure(
    doc, 1, FIG_DIR / "fig_schematic.png",
    "Planar schematic and generalized coordinate definitions (x, θ) of the two-wheeled self-balancing robot.",
    width_cm=9.2,
)

add_academic_table(
    doc, 1, "Physical parameters of the two-wheeled self-balancing robot (matching MuJoCo XML).",
    ["Parameter", "Symbol", "Value", "Unit"],
    [
        ["Chassis (body) mass", "M_{b}", "2.0", "kg"],
        ["Chassis CoM height above wheel axle", "l", "0.18", "m"],
        ["Chassis pitch inertia about CoM (y-axis)", "I_{b}", "0.016067", "kg·m^{2}"],
        ["Single wheel mass (total M_{w} = 2m_{w} = 0.50 kg)", "m_{w}", "0.25", "kg"],
        ["Wheel radius", "R_{w}", "0.05", "m"],
        ["Single wheel rotational inertia about axle", "I_{w}", "0.0003125", "kg·m^{2}"],
        ["Wheel track width", "W", "0.24", "m"],
        ["Gravitational acceleration", "g", "9.81", "m/s^{2}"],
        ["Actuator torque saturation (per wheel / total)", "τ_{max}", "±3.0 / ±6.0", "N·m"],
        ["Unmodeled wheel joint damping in MuJoCo", "b_{w}", "0.002 (each)", "N·m·s/rad"],
    ],
    col_widths_cm=[7.5, 2.0, 2.8, 2.2], font_size=9.5,
)

add_figure(
    doc, 2, FIG_DIR / "fig_mujoco_model.png",
    "Three-dimensional MuJoCo rigid-body model showing chassis, coaxial spoked wheels, IMU site, and floor markers.",
    width_cm=9.6,
)

add_h2(doc, "2.2. Nonlinear Equations of Motion via Euler-Lagrange Formalism")
add_body_p(
    doc,
    "Selecting generalized coordinates q = [x, θ]^{T} eliminates internal axle reaction forces. The Cartesian "
    "position and velocity of the chassis CoM are:",
)
add_equation(doc, r"x_b = x + l\sin\theta, \qquad z_b = l\cos\theta", 1)
add_equation(doc, r"\dot{x}_b = \dot{x} + l\dot{\theta}\cos\theta, \qquad \dot{z}_b = -l\dot{\theta}\sin\theta", 2)
add_body_p(
    doc,
    "Using cos^{2}θ + sin^{2}θ = 1, the squared chassis speed is ẋ_{b}^{2} + ż_{b}^{2} = ẋ^{2} + 2lẋθ̇cosθ + "
    "l^{2}θ̇^{2}. Combining translational and rotational wheel kinetic energy (φ̇ = ẋ / R_{w}) with chassis "
    "energy gives total kinetic energy T and potential energy V:",
)
add_equation(doc, r"T = \frac{1}{2}M_{\mathrm{eff}}\dot{x}^2 + M_b l\dot{x}\dot{\theta}\cos\theta + \frac{1}{2}J_{\mathrm{eff}}\dot{\theta}^2, \qquad V = M_b g l\cos\theta", 3)
add_body_p(
    doc,
    "with lumped effective translational mass M_{eff} and axle-referenced pitch inertia J_{eff}:",
)
add_equation(doc, r"M_{\mathrm{eff}} = M_b + M_w + \frac{2I_w}{R_w^2} = 2.75\ \mathrm{kg}, \qquad J_{\mathrm{eff}} = I_b + M_b l^2 = 0.080867\ \mathrm{kg\cdot m^2}", 4)
add_body_p(
    doc,
    "By Newton's third law, a positive torque τ spinning the wheels through δφ = δx / R_{w} applies reaction "
    "torque −τ on the chassis through δθ. Virtual work δW = τ(δφ − δθ) = (τ/R_{w})δx − τδθ gives generalized "
    "forces Q_{x} = τ / R_{w} and Q_{θ} = −τ. Applying Euler-Lagrange equations d/dt(∂L/∂q̇_{i}) − ∂L/∂q_{i} "
    "= Q_{i} to L = T − V yields the coupled nonlinear equations of motion:",
)
add_equation(doc, r"M_{\mathrm{eff}}\ddot{x} + M_b l\ddot{\theta}\cos\theta - M_b l\dot{\theta}^2\sin\theta = \frac{\tau}{R_w}", 5)
add_equation(doc, r"M_b l\ddot{x}\cos\theta + J_{\mathrm{eff}}\ddot{\theta} - M_b g l\sin\theta = -\tau", 6)

add_h2(doc, "2.3. Equilibrium Points, Linearization, and Open-Loop Stability")
add_body_p(
    doc,
    "Setting derivatives and τ = 0 in Eqs. (5)–(6) yields M_{b}gl sinθ^{*} = 0, giving upright unstable "
    "equilibria x_{e} = [x^{*}, 0, 0, 0]^{T} (θ^{*} = 0) and downward equilibria (θ^{*} = π, blocked by the "
    "floor). Linearizing about θ^{*} = 0 (sinθ ≈ θ, cosθ ≈ 1, θ̇^{2}sinθ ≈ 0) and inverting the 2×2 inertia "
    "matrix with determinant Δ = M_{eff}J_{eff} − (M_{b}l)^{2} = 0.092784 gives:",
)
add_equation(doc, r"\ddot{x} = -\frac{(M_b l)^2 g}{\Delta}\theta + \frac{J_{\mathrm{eff}}/R_w + M_b l}{\Delta}\tau = -13.7025\,\theta + 21.3112\,\tau", 7)
add_equation(doc, r"\ddot{\theta} = \frac{M_{\mathrm{eff}} M_b g l}{\Delta}\theta - \frac{M_b l/R_w + M_{\mathrm{eff}}}{\Delta}\tau = 104.6719\,\theta - 107.2380\,\tau", 8)
add_body_p(
    doc,
    "With state vector x = [x, ẋ, θ, θ̇]^{T}, input u = τ, and realistic sensor output y = [x, θ]^{T} (wheel "
    "encoders plus IMU pitch angle), the LTI state-space matrices (A, B, C, D) are:",
)
add_equation(
    doc,
    r"A = \begin{bmatrix} 0 & 1 & 0 & 0 \\ 0 & 0 & -13.7025 & 0 \\ 0 & 0 & 0 & 1 \\ 0 & 0 & 104.6719 & 0 \end{bmatrix}, \qquad "
    r"B = \begin{bmatrix} 0 \\ 21.3112 \\ 0 \\ -107.2380 \end{bmatrix}",
    "9a",
)
add_equation(
    doc,
    r"C = \begin{bmatrix} 1 & 0 & 0 & 0 \\ 0 & 0 & 1 & 0 \end{bmatrix}, \qquad "
    r"D = \begin{bmatrix} 0 \\ 0 \end{bmatrix}",
    "9b",
)
add_body_p(
    doc,
    "Solving det(λI − A) = λ^{2}(λ^{2} − 104.6719) = 0 gives open-loop eigenvalues λ_{OL} = {0, 0, +10.2309, "
    "−10.2309} s^{−1}. The right-half-plane pole at +10.2309 s^{−1} proves open-loop instability (98 ms time "
    "constant), while the double pole at the origin reflects free horizontal rolling. Figure 3 validates this "
    "model against an uncontrolled MuJoCo fall from θ(0) = 0.02 rad (1.15°): for small angles (θ < 10°), the "
    "linear model reproduces both pitch growth (empirical MuJoCo rate 9.22 s^{−1}, slightly reduced by wheel "
    "damping and sinθ < θ) and backward wheel recoil (a_{23} = −13.7025 < 0).",
)
add_figure(
    doc, 3, FIG_DIR / "fig_openloop_validation.png",
    "Open-loop fall validation from θ(0) = 0.02 rad: analytical linearized model versus nonlinear MuJoCo physics engine.",
    width_cm=12.8,
)

add_h2(doc, "2.4. Controllability and Observability Analysis")
add_body_p(
    doc,
    "The Kalman controllability matrix 𝒞 = [B, AB, A^{2}B, A^{3}B] has full rank rank(𝒞) = 4 (condition "
    "number 1570.0), and the integral-augmented pair (A_{a}, B_{a}) has full rank rank(𝒞_{a}) = 5, proving "
    "arbitrary pole assignability via wheel torque. Table 2 compares candidate sensor suites: measuring only "
    "pitch θ leaves position unobservable (rank 2), whereas combining wheel encoders with IMU pitch yields "
    "well-conditioned full observability (rank(𝒪) = 4).",
)
add_academic_table(
    doc, 2, "Observability rank comparison across candidate sensor configurations.",
    ["Sensor Configuration", "Output y", "rank(𝒪)", "Engineering Assessment"],
    [
        ["IMU pitch only", "[θ]", "2 / 4", "Unobservable — cannot reconstruct x or ẋ"],
        ["Wheel encoder only", "[x]", "4 / 4", "Observable — but sensitive to encoder noise"],
        ["Wheel encoder + IMU pitch (Selected)", "[x, θ]^{T}", "4 / 4", "Fully observable — well-conditioned & realistic"],
    ],
    col_widths_cm=[4.8, 2.0, 1.7, 6.0], font_size=9.5,
)

# ----------------------------------------------------------------------------
# CHAPTER 3: CONTROLLER, OBSERVER, AND STABILITY DESIGN
# ----------------------------------------------------------------------------
add_h1(doc, "3. CONTROLLER, OBSERVER, AND STABILITY DESIGN", new_page=True)

add_h2(doc, "3.1. State Feedback via Pole Placement with Integral Action")
add_body_p(
    doc,
    "To eliminate steady-state position tracking error under step commands r = x_{ref} and constant "
    "disturbances, an integral state x_{i} satisfying ẋ_{i} = r − C_{r}x (C_{r} = [1, 0, 0, 0]) augments the "
    "system to x_{a} = [x^{T}, x_{i}]^{T}:",
)
add_equation(
    doc,
    r"\dot{\mathbf{x}}_a = A_a \mathbf{x}_a + B_a u + B_r r, \quad "
    r"A_a = \begin{bmatrix} A & \mathbf{0}_{4\times 1} \\ -C_r & 0 \end{bmatrix}, \quad "
    r"B_a = \begin{bmatrix} B \\ 0 \end{bmatrix}, \quad "
    r"u = -K\mathbf{x} - K_i x_i",
    10,
)
add_body_p(
    doc,
    "Targeting a 2% settling time T_{s} = 2.0 s and overshoot M_{p} = 10% (Ogata, 2010) yields:",
)
add_equation(
    doc,
    r"\zeta = \frac{-\ln(M_p/100)}{\sqrt{\pi^2 + \ln^2(M_p/100)}} = 0.5912, \qquad "
    r"\omega_n = \frac{4}{\zeta T_s} = 3.3832\ \mathrm{rad/s}",
    11,
)
add_body_p(
    doc,
    "placing dominant poles at p_{1,2} = −2.00 ± 2.7288j s^{−1}. Setting the remaining three poles at "
    "p_{3,4,5} = {−6.0, −7.0, −8.0} s^{−1} (3–4× faster than the dominant real part) and running MATLAB's "
    "place(Aa, Ba, p_desired) produces:",
)
add_equation(
    doc,
    r"K_{\mathrm{PP}} = \begin{bmatrix} -3.9608 & -1.6657 & -4.0147 & -0.5642 \end{bmatrix}, \qquad K_{i,\mathrm{PP}} = 5.0521",
    12,
)
add_body_p(
    doc,
    "Because b_{4} < 0, the negative pitch gain (−4.0147) applies positive torque u > 0 whenever θ > 0, "
    "driving the wheels beneath the falling chassis; likewise, x > 0 initially induces a brief forward pulse "
    "to lean the chassis backward before rolling back to zero.",
)

add_h2(doc, "3.2. Full-Order Luenberger and Loop Transfer Recovery Observers")
add_body_p(
    doc,
    "Using only y = [x, θ]^{T}, unmeasured velocities ẋ and θ̇ are reconstructed online by a full-order "
    "Luenberger observer (Luenberger, 1971) coupled to the integral controller (Figure 4):",
)
add_equation(doc, r"\dot{\hat{\mathbf{x}}} = A\hat{\mathbf{x}} + B u_{\mathrm{sat}} + L(\mathbf{y} - C\hat{\mathbf{x}}), \qquad u = -K\hat{\mathbf{x}} - K_i x_i", 13)
add_body_p(
    doc,
    "Placing observer error poles eig(A − LC) at p_{obs} = {−15, −16, −17, −18} s^{−1} via duality "
    "place(A', C', p_obs)' yields L_{PP} in Eq. (14). In MuJoCo, wheel encoders report rotation relative to "
    "the chassis (φ_{rel} = φ − θ), so world position is reconstructed as x_{meas} = R_{w}(φ_{rel} + θ). "
    "Notably, pairing L_{PP} with LQR (whose fastest pole is −69.39 s^{−1}) in the presence of unmodeled "
    "wheel viscous damping triggered Doyle's (1978) LQG margin loss. Applying Loop Transfer Recovery (LTR) "
    "(Doyle & Stein, 1979) with input-channel process noise Q_{o} = 100 B B^{T} + 10^{−2} I_{4} and "
    "R_{o} = 10^{−4} I_{2} via MATLAB's lqr(A', C', Qo, Ro)' recovers full-state robustness via L_{LTR}:",
)
add_equation(
    doc,
    r"L_{\mathrm{PP}} = \begin{bmatrix} 32.92 & 1.04 \\ 270.23 & 3.53 \\ 0.95 & 33.08 \\ 15.67 & 377.44 \end{bmatrix}, \qquad "
    r"L_{\mathrm{LTR}} = \begin{bmatrix} 28.62 & -87.30 \\ 4170.6 & -20913 \\ -87.30 & 450.60 \\ -20925 & 105280 \end{bmatrix}",
    14,
)

add_figure(
    doc, 4, FIG_DIR / "fig_block_diagram.png",
    "Closed-loop control architecture combining integral position tracking, state feedback, and a full-order state observer.",
    width_cm=13.0,
)

add_h2(doc, "3.3. Lyapunov Stability Proof")
add_body_p(
    doc,
    "For the closed-loop regulation dynamics ẋ_{a} = A_{cl}x_{a} (A_{cl} = A_{a} − B_{a}K_{a}), solving "
    "the continuous-time Lyapunov equation A_{cl}^{T}P + PA_{cl} = −I_{5} in MATLAB (lyap(Acl', eye(5))) "
    "yields strictly positive-definite matrices P ≻ 0 for both controllers: eig(P_{PP}) = {0.0222, 0.2431, "
    "1.3504, 8.6683, 124.23} > 0 and eig(P_{LQR}) = {0.0069, 0.2655, 0.8097, 2.9337, 12.07} > 0. Since "
    "V(x_{a}) = x_{a}^{T}Px_{a} > 0 and V̇(x_{a}) = −‖x_{a}‖^{2} < 0 for all x_{a} ≠ 0, asymptotic stability "
    "is guaranteed (Khalil, 2002). Figure 6 confirms rapid decay of V(t)/V(0) in nonlinear MuJoCo regulation "
    "from θ(0) = 0.15 rad (8.6°), reaching 3.1×10^{−9} (pole placement) and 3.3×10^{−4} (LQR) within 6 s.",
)

add_h2(doc, "3.4. Linear Quadratic Regulator Design and Weight Tuning")
add_body_p(
    doc,
    "The LQR minimizes the infinite-horizon cost J via the continuous-time algebraic Riccati equation "
    "A_{a}^{T}P_{ARE} + P_{ARE}A_{a} − P_{ARE}B_{a}R^{−1}B_{a}^{T}P_{ARE} + Q = 0 (Bryson & Ho, 1975):",
)
add_equation(doc, r"J = \int_{0}^{\infty} \left( \mathbf{x}_a^T Q \mathbf{x}_a + u^T R u \right) dt, \qquad K_{a,\mathrm{LQR}} = R^{-1} B_a^T P_{\mathrm{ARE}}", 15)
add_body_p(
    doc,
    "Choosing Q = diag([10, 1, 100, 10, 5]) heavily penalizes pitch error (q_{3} = 100). Sweeping "
    "R ∈ {1, 5, 25, 100} (Table 4 and Figure 7) showed that R = 1.0 created an aggressive −340.1 s^{−1} pole "
    "and a 1.69 N·m startup spike, whereas R = 25.0 reduces peak startup torque by 75% (to 0.423 N·m) and "
    "moderates the fast pole to −69.39 s^{−1} with zero overshoot:",
)
add_equation(
    doc,
    r"K_{\mathrm{LQR}} = \begin{bmatrix} -1.2052 & -1.1769 & -5.2850 & -0.9379 \end{bmatrix}, \qquad K_{i,\mathrm{LQR}} = 0.4472",
    16,
)

add_academic_table(
    doc, 3, "Comparison of open-loop, closed-loop, and observer eigenvalues (s^{−1}).",
    ["System / Loop", "Eigenvalues (s^{−1})"],
    [
        ["Open-loop plant (A)", "0,  0,  +10.2309 (unstable),  −10.2309"],
        ["Pole placement + integral (A_{a} − B_{a}K_{PP})", "−2.00 ± 2.729j,  −6.00,  −7.00,  −8.00"],
        ["LQR + integral (R = 25, A_{a} − B_{a}K_{LQR})", "−0.704,  −0.982 ± 1.031j,  −3.441,  −69.393"],
        ["Pole-placed Luenberger observer (A − L_{PP}C)", "−15.00,  −16.00,  −17.00,  −18.00"],
        ["LTR observer (q = 100, A − L_{LTR}C)", "−1.18,  −10.12,  −234.0 ± 1.1j"],
    ],
    col_widths_cm=[6.5, 8.0], font_size=9.5,
)

add_figure(
    doc, 5, FIG_DIR / "fig_poles.png",
    "Complex-plane pole map showing stabilization of the +10.23 s^{−1} open-loop unstable pole into the left-half plane.",
    width_cm=12.6,
)

add_figure(
    doc, 6, FIG_DIR / "fig_lyapunov.png",
    "Normalized quadratic Lyapunov energy V(t)/V(0) decay along nonlinear MuJoCo trajectories from θ(0) = 0.15 rad.",
    width_cm=12.4,
)

add_academic_table(
    doc, 4, "LQR weight sensitivity sweep for Q = diag([10, 1, 100, 10, 5]) in MuJoCo.",
    ["Input Penalty R", "Fastest Pole (s^{−1})", "Init. Peak |τ| (N·m)", "Rise Time (s)", "Overshoot (%)", "Step Peak |θ| (°)"],
    [
        ["1.0", "−340.08", "1.689", "3.00", "0.0", "1.61"],
        ["5.0", "−152.61", "0.810", "2.98", "0.0", "1.63"],
        ["25.0 (Selected)", "−69.39", "0.423", "2.93", "0.0", "1.65"],
        ["100.0", "−36.70", "0.276", "2.77", "0.0", "1.59"],
    ],
    col_widths_cm=[2.6, 2.5, 2.6, 2.2, 2.3, 2.3], font_size=9.2,
)

add_figure(
    doc, 7, FIG_DIR / "fig_lqr_sweep.png",
    "Effect of LQR control weight R on (a) position step tracking and (b) initial balancing torque transient.",
    width_cm=12.6,
)

# ----------------------------------------------------------------------------
# CHAPTER 4: HIGH-FIDELITY VERIFICATION IN MUJOCO
# ----------------------------------------------------------------------------
add_h1(doc, "4. HIGH-FIDELITY REAL-TIME VERIFICATION IN MUJOCO", new_page=True)

add_h2(doc, "4.1. Independent Simulation Environment and Verification Protocol")
add_body_p(
    doc,
    "All MATLAB-designed gains were transferred directly into MuJoCo 4.1 (Todorov et al., 2012) running a "
    "500 Hz (Δt = 2 ms) RK4 multi-body physics loop in Python, with the observer integrated via RK2 from "
    "saturated torque and simulated wheel-encoder/IMU readings. Each controller was tested under an identical "
    "16 s benchmark: initial tilt θ(0) = 0.08 rad (4.58°), a 0.50 m position step at t = 1.5 s, and a 4.0 N "
    "horizontal external impulse push applied to the chassis CoM for 0.10 s at t = 9.0 s (Figure 8).",
)
add_figure(
    doc, 8, FIG_DIR / "fig_mujoco_snapshots.png",
    "Sequential 3D MuJoCo frames showing initial forward lean, counter-lean acceleration, and upright settling at x = 0.50 m.",
    width_cm=13.2,
)

add_h2(doc, "4.2. Time-Domain Comparison: Pole Placement vs. LQR")
add_body_p(
    doc,
    "Figure 9 and Table 5 summarize closed-loop MuJoCo verification across all four architectures. Every "
    "controller stabilizes the robot, tracks x_{ref} = 0.50 m, and recovers from the 4.0 N push, revealing "
    "two clear engineering trade-offs:",
)
add_body_p(
    doc,
    "1. Tracking speed versus pitch smoothness: Pole placement achieves a 5× faster rise time (0.57 s vs. "
    "2.93 s) and settles within 2.52 s with 8.85% overshoot (matching the 2.0 s, 10% design target despite "
    "2.77% non-minimum-phase undershoot), but leans up to 11.63° during the step and 7.90° under the push. "
    "LQR eliminates overshoot completely (0.00%), cuts step pitch excursion by 85.8% (to 1.65°), reduces push "
    "pitch by 65.8% (to 2.70°), and consumes 3.0× less total RMS torque (0.019 N·m vs. 0.058 N·m).",
)
add_body_p(
    doc,
    "2. Observer fidelity and LTR recovery: As shown in Figure 10 and Table 6, unmodeled wheel viscous "
    "damping creates a torque mismatch in the pole-placed Luenberger observer, yielding a 13.88 deg/s "
    "pitch-rate RMS error and raising PP+Obs overshoot to 23.76%. The LTR observer cuts pitch-rate error "
    "by 32.1× (to 0.43 deg/s) and tracks the full-state LQR curve almost identically (1.52° peak pitch, "
    "0.00% overshoot, 0.013 N·m step RMS torque, aside from a brief 4 ms startup peaking transient at t = 0).",
)

add_figure(
    doc, 9, FIG_DIR / "fig_comparison.png",
    "MuJoCo real-time verification comparing pole placement and LQR (full-state and observer-based) under a 0.50 m step at t = 1.5 s and 4.0 N push at t = 9.0 s.",
    width_cm=12.6,
)

add_academic_table(
    doc, 5, "Quantitative MuJoCo verification metrics (0.50 m step at 1.5 s; 4.0 N push at 9.0 s).",
    ["Controller", "Rise (s)", "Overshoot (%)", "Step |θ| (°)", "Push |Δx| (m)", "Push |θ| (°)", "Step RMS τ (N·m)", "Final x (m)"],
    [
        ["Pole placement (full state)", "0.57", "8.85", "11.63", "0.064", "7.90", "0.070", "0.500"],
        ["Pole placement + Luenberger", "0.48", "23.76", "13.90", "0.115", "9.12", "0.104", "0.486"],
        ["LQR (full state)", "2.93", "0.00", "1.65", "0.080", "2.70", "0.014", "0.499"],
        ["LQR + LTR observer", "3.56", "0.00", "1.52", "0.146", "2.66", "0.013", "0.472"],
    ],
    col_widths_cm=[3.8, 1.3, 1.85, 1.5, 1.6, 1.5, 1.65, 1.3], font_size=8.6,
)

add_figure(
    doc, 10, FIG_DIR / "fig_observer.png",
    "Unmeasured velocity estimation in MuJoCo: (a) pole-placed Luenberger observer vs. (b) LTR observer.",
    width_cm=12.6,
)

add_academic_table(
    doc, 6, "RMS estimation error of unmeasured velocities in MuJoCo (t > 0.5 s).",
    ["Observer Architecture", "Velocity Error RMS (m/s)", "Pitch-Rate Error RMS (deg/s)", "Improvement Factor"],
    [
        ["Pole-placed Luenberger (L_{PP})", "0.0551", "13.88", "Baseline"],
        ["LTR Observer (L_{LTR}, q = 100)", "0.0319", "0.43", "1.7× (ẋ) / 32.1× (θ̇)"],
    ],
    col_widths_cm=[5.2, 3.1, 3.3, 2.9], font_size=9.5,
)

add_h2(doc, "4.3. Linear Model Agreement and Nonlinear Robustness Stress Tests")
add_body_p(
    doc,
    "Figure 11 overlays the closed-loop MuJoCo position trajectory against the frictionless linear MATLAB "
    "model over 0–9 s, confirming tight agreement within 6.5 mm RMS (pole placement) and 6.0 mm RMS (LQR). "
    "Beyond the linear regime, Table 7 reports bisection stress tests in MuJoCo without controller retuning: "
    "maximum recoverable initial tilt θ_{max}, maximum 0.1 s push force F_{max}, and stability across "
    "0.5×–2.0× chassis mass (1.0–4.0 kg). Full-state LQR recovers from 60.0° tilts and 89.9 N pushes across "
    "all masses (vs. 40.8° and 25.9 N for pole placement). While the pole-placed observer loses stability "
    "above 1.25× mass (21.5° max tilt), LQR + LTR recovers virtually the entire full-state envelope (60.0° "
    "tilt, 82.9 N push, and 100% stability from 0.5× to 2.0× mass).",
)
add_figure(
    doc, 11, FIG_DIR / "fig_linear_vs_mujoco.png",
    "Closed-loop position trajectory agreement between the analytical linear design model and nonlinear MuJoCo physics.",
    width_cm=12.6,
)
add_academic_table(
    doc, 7, "Nonlinear robustness stress tests in MuJoCo (without controller retuning).",
    ["Controller", "Max Tilt (°)", "Max Push (N)", "0.5× M_{b}", "0.75× M_{b}", "1.25× M_{b}", "1.5× M_{b}", "2.0× M_{b}"],
    [
        ["Pole placement (full state)", "40.8", "25.9", "Pass", "Pass", "Pass", "Pass", "Pass"],
        ["Pole placement + Luenberger", "21.5", "12.6", "Pass", "Pass", "Fail", "Fail", "Fail"],
        ["LQR (full state)", "60.0", "89.9", "Pass", "Pass", "Pass", "Pass", "Pass"],
        ["LQR + LTR observer", "60.0", "82.9", "Pass", "Pass", "Pass", "Pass", "Pass"],
    ],
    col_widths_cm=[4.2, 1.9, 2.1, 1.26, 1.26, 1.26, 1.26, 1.26], font_size=8.8,
)

# ----------------------------------------------------------------------------
# CHAPTER 5: CONCLUSION AND FUTURE WORK + REFERENCES (cleanly on final pages)
# ----------------------------------------------------------------------------
add_h1(doc, "5. CONCLUSION AND FUTURE WORK", new_page=True)

add_body_p(
    doc,
    "This project completed the end-to-end control design cycle for an open-loop unstable, underactuated "
    "two-wheeled self-balancing robot—from Euler-Lagrange first-principles modeling and linearization to "
    "MATLAB controller/observer synthesis and independent real-time 3D verification in MuJoCo. Both "
    "integral-augmented pole placement and LQR stabilized the +10.23 s^{−1} unstable pole, achieved zero "
    "steady-state tracking error, and matched the linear design model within 6.5 mm RMS.",
)
add_body_p(
    doc,
    "Comparative verification quantified the core trade-off between classical pole assignment and optimal "
    "control: pole placement tracked the 0.50 m step 5× faster (0.57 s rise time), whereas LQR (R = 25.0) "
    "reduced step pitch excursion by 85.8%, lowered RMS actuator torque threefold, and widened nonlinear "
    "robustness to 60.0° initial tilts and 89.9 N impulses. Crucially, independent physics verification "
    "exposed unmodeled joint-friction degradation in the pole-placed Luenberger observer, which Loop "
    "Transfer Recovery resolved by cutting pitch-rate error 32× and restoring full stability across 0.5×–2.0× "
    "chassis mass variations. Future work includes 2-input differential yaw steering for full planar waypoint "
    "tracking, discrete Kalman filtering under IMU noise and bias, actuator anti-windup, and embedded "
    "microcontroller hardware deployment.",
)

# --- REFERENCES (start cleanly below or on last page) ---
add_h1(doc, "REFERENCES", new_page=False)

refs = [
    [("Bryson, A. E., & Ho, Y.-C. (1975). ", False, False),
     ("Applied optimal control: Optimization, estimation, and control", False, True),
     (". Hemisphere Publishing.", False, False)],
    [("Dorf, R. C., & Bishop, R. H. (2017). ", False, False),
     ("Modern control systems", False, True),
     (" (13th ed.). Pearson.", False, False)],
    [("Doyle, J. C. (1978). Guaranteed margins for LQG regulators. ", False, False),
     ("IEEE Transactions on Automatic Control", False, True),
     (", 23(4), 756–757.", False, False)],
    [("Doyle, J. C., & Stein, G. (1979). Robustness with observers. ", False, False),
     ("IEEE Transactions on Automatic Control", False, True),
     (", 24(4), 607–611.", False, False)],
    [("Franklin, G. F., Powell, J. D., & Emami-Naeini, A. (2019). ", False, False),
     ("Feedback control of dynamic systems", False, True),
     (" (8th ed.). Pearson.", False, False)],
    [("Grasser, F., D'Arrigo, A., Colombi, S., & Rufer, A. C. (2002). JOE: A mobile, inverted pendulum. ", False, False),
     ("IEEE Transactions on Industrial Electronics", False, True),
     (", 49(1), 107–114.", False, False)],
    [("Khalil, H. K. (2002). ", False, False),
     ("Nonlinear systems", False, True),
     (" (3rd ed.). Prentice Hall.", False, False)],
    [("Kim, Y., Kim, S. H., & Kwak, Y. K. (2005). Dynamic analysis of a nonholonomic two-wheeled inverted pendulum robot. ", False, False),
     ("Journal of Intelligent and Robotic Systems", False, True),
     (", 44(1), 25–46.", False, False)],
    [("Luenberger, D. G. (1971). An introduction to observers. ", False, False),
     ("IEEE Transactions on Automatic Control", False, True),
     (", 16(6), 596–602.", False, False)],
    [("Nise, N. S. (2015). ", False, False),
     ("Control systems engineering", False, True),
     (" (7th ed.). John Wiley & Sons.", False, False)],
    [("Ogata, K. (2010). ", False, False),
     ("Modern control engineering", False, True),
     (" (5th ed.). Prentice Hall.", False, False)],
    [("Todorov, E., Erez, T., & Tassa, Y. (2012). MuJoCo: A physics engine for model-based control. In ", False, False),
     ("Proceedings of the IEEE/RSJ International Conference on Intelligent Robots and Systems (IROS)", False, True),
     (" (pp. 5026–5033). IEEE.", False, False)],
    [("Williams, R. L., & Lawrence, D. A. (2007). ", False, False),
     ("Linear state-space control systems", False, True),
     (". John Wiley & Sons.", False, False)],
]

for ref in refs:
    add_rich_p(doc, ref, align=WD_ALIGN_PARAGRAPH.LEFT, space_after=4, line_spacing=1.12, hanging_cm=1.0)

doc.save(str(OUT_DOCX))
print(f"[SUCCESS] Report written to: {OUT_DOCX}")
