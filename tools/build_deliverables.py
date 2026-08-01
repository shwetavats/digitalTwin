#!/usr/bin/env python3
"""Build the OncoTwin-BRCA synopsis and presentation.

The script deliberately separates observed evidence from expected project results.
It uses the college's supplied PowerPoint as the visual template and produces an
editable DOCX, a PPTX, and a short handoff note in ``final_deliverables``.
"""

from __future__ import annotations

import io
import math
import os
import sys
import textwrap
from pathlib import Path
from typing import Iterable, Sequence

from PIL import Image, ImageDraw, ImageFont
from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor as DocxRGB
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_AUTO_SHAPE_TYPE, MSO_SHAPE_TYPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches as PInches
from pptx.util import Pt as PPt


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "final_deliverables"
PPT_TEMPLATE = Path(
    os.getenv(
        "ONCOTWIN_PPT_TEMPLATE",
        str(ROOT / "source_materials" / "PPT Format of Project 2026-27.pptx"),
    )
).expanduser()

DOCX_PATH = OUT / "OncoTwin_BRCA_Project_Synopsis_2026-27.docx"
PPTX_PATH = OUT / "OncoTwin_BRCA_Project_Presentation_2026-27.pptx"
HANDOFF_PATH = OUT / "READ_ME_FIRST.txt"

PROJECT_TITLE = (
    "OncoTwin-BRCA: An Explainable Digital Twin for "
    "Longitudinal Breast Cancer Recurrence-Risk Monitoring"
)
SHORT_TITLE = "OncoTwin-BRCA"
PROJECT_ID = "[Enter Project ID]"
STUDENTS = [
    ("[Student Name 1]", "[Roll No.]"),
    ("[Student Name 2]", "[Roll No.]"),
    ("[Student Name 3]", "[Roll No.]"),
    ("[Student Name 4]", "[Roll No.]"),
]
SUPERVISOR = "[Supervisor Name]"
SUPERVISOR_DESIGNATION = "[Designation]"


# Shared palette, aligned to the supplied institutional template.
NAVY = "18313A"
TEAL = "007C78"
GOLD = "B59650"
BLUE = "1F4FD6"
INK = "20272B"
MUTED = "59666D"
LIGHT_TEAL = "E5F3F1"
LIGHT_GOLD = "F5EFE2"
LIGHT_BLUE = "EAF0FF"
LIGHT_GRAY = "F2F4F5"
MID_GRAY = "D8DEE1"
WHITE = "FFFFFF"
RED = "B64C4A"
LIGHT_RED = "F9E9E8"
GREEN = "2B7A58"


def hex_rgb(value: str) -> tuple[int, int, int]:
    value = value.lstrip("#")
    return tuple(int(value[i : i + 2], 16) for i in (0, 2, 4))


def docx_rgb(value: str) -> DocxRGB:
    return DocxRGB(*hex_rgb(value))


def ppt_rgb(value: str) -> RGBColor:
    return RGBColor(*hex_rgb(value))


def set_cell_shading(cell, fill: str) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = tc_pr.find(qn("w:shd"))
    if shd is None:
        shd = OxmlElement("w:shd")
        tc_pr.append(shd)
    shd.set(qn("w:fill"), fill)


def set_cell_margins(cell, top=90, start=90, bottom=90, end=90) -> None:
    tc = cell._tc
    tc_pr = tc.get_or_add_tcPr()
    tc_mar = tc_pr.first_child_found_in("w:tcMar")
    if tc_mar is None:
        tc_mar = OxmlElement("w:tcMar")
        tc_pr.append(tc_mar)
    for margin, value in (("top", top), ("start", start), ("bottom", bottom), ("end", end)):
        node = tc_mar.find(qn(f"w:{margin}"))
        if node is None:
            node = OxmlElement(f"w:{margin}")
            tc_mar.append(node)
        node.set(qn("w:w"), str(value))
        node.set(qn("w:type"), "dxa")


def set_repeat_table_header(row) -> None:
    tr_pr = row._tr.get_or_add_trPr()
    tbl_header = OxmlElement("w:tblHeader")
    tbl_header.set(qn("w:val"), "true")
    tr_pr.append(tbl_header)


def prevent_row_split(row) -> None:
    tr_pr = row._tr.get_or_add_trPr()
    cant_split = OxmlElement("w:cantSplit")
    tr_pr.append(cant_split)


def set_run_font(run, name="Times New Roman", size=12, bold=None, color=INK, italic=None) -> None:
    run.font.name = name
    run._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), name)
    run.font.size = Pt(size)
    if bold is not None:
        run.bold = bold
    if italic is not None:
        run.italic = italic
    run.font.color.rgb = docx_rgb(color)


def set_paragraph_keep(paragraph, *, keep_with_next=False, keep_together=False) -> None:
    paragraph.paragraph_format.keep_with_next = keep_with_next
    paragraph.paragraph_format.keep_together = keep_together


def add_page_number(paragraph) -> None:
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = paragraph.add_run()
    fld_char1 = OxmlElement("w:fldChar")
    fld_char1.set(qn("w:fldCharType"), "begin")
    instr_text = OxmlElement("w:instrText")
    instr_text.set(qn("xml:space"), "preserve")
    instr_text.text = " PAGE "
    fld_char2 = OxmlElement("w:fldChar")
    fld_char2.set(qn("w:fldCharType"), "end")
    run._r.append(fld_char1)
    run._r.append(instr_text)
    run._r.append(fld_char2)
    set_run_font(run, size=9, color=MUTED)


def add_body_paragraph(
    doc: Document,
    text: str,
    *,
    bold_lead: str | None = None,
    indent: float | None = None,
    space_after: float = 6,
    keep_together: bool = False,
    size: float = 12,
) -> object:
    p = doc.add_paragraph()
    p.style = doc.styles["Normal"]
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.space_after = Pt(space_after)
    if indent is not None:
        p.paragraph_format.left_indent = Inches(indent)
    if bold_lead and text.startswith(bold_lead):
        r1 = p.add_run(bold_lead)
        set_run_font(r1, size=size, bold=True)
        r2 = p.add_run(text[len(bold_lead) :])
        set_run_font(r2, size=size)
    else:
        r = p.add_run(text)
        set_run_font(r, size=size)
    set_paragraph_keep(p, keep_together=keep_together)
    return p


def add_bullets(
    doc: Document,
    items: Sequence[str],
    *,
    level=0,
    size=12,
    color=INK,
    space_after=2,
) -> None:
    for item in items:
        p = doc.add_paragraph(style="List Bullet" if level == 0 else "List Bullet 2")
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        p.paragraph_format.space_after = Pt(space_after)
        p.paragraph_format.line_spacing = 1.35
        r = p.add_run(item)
        set_run_font(r, size=size, color=color)


def add_numbered(doc: Document, items: Sequence[str], *, size=12) -> None:
    for item in items:
        p = doc.add_paragraph(style="List Number")
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        p.paragraph_format.space_after = Pt(2)
        p.paragraph_format.line_spacing = 1.35
        r = p.add_run(item)
        set_run_font(r, size=size)


def add_doc_heading(doc: Document, text: str, level=1, *, page_break=False) -> object:
    if page_break:
        doc.add_page_break()
    p = doc.add_paragraph(style=f"Heading {level}")
    p.add_run(text)
    return p


def set_table_cell_text(
    cell,
    text: str,
    *,
    size=9.5,
    bold=False,
    color=INK,
    align=WD_ALIGN_PARAGRAPH.LEFT,
    font="Times New Roman",
) -> None:
    cell.text = ""
    cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
    set_cell_margins(cell)
    p = cell.paragraphs[0]
    p.alignment = align
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.line_spacing = 1.05
    r = p.add_run(text)
    set_run_font(r, name=font, size=size, bold=bold, color=color)


def style_doc_table(
    table,
    *,
    header_fill=NAVY,
    header_color=WHITE,
    font_size=9.5,
    widths: Sequence[float] | None = None,
) -> None:
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.style = "Table Grid"
    if widths:
        for row in table.rows:
            for i, width in enumerate(widths):
                if i < len(row.cells):
                    row.cells[i].width = Inches(width)
    for row_i, row in enumerate(table.rows):
        prevent_row_split(row)
        if row_i == 0:
            set_repeat_table_header(row)
        for cell in row.cells:
            if row_i == 0:
                set_cell_shading(cell, header_fill)
                for p in cell.paragraphs:
                    for r in p.runs:
                        set_run_font(r, size=font_size, bold=True, color=header_color)
            elif row_i % 2 == 0:
                set_cell_shading(cell, LIGHT_GRAY)


def add_table_caption(doc: Document, text: str) -> None:
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(3)
    p.paragraph_format.space_after = Pt(7)
    r = p.add_run(text)
    set_run_font(r, size=10, italic=True, color=MUTED)
    set_paragraph_keep(p, keep_together=True)


def add_figure_caption(doc: Document, text: str) -> None:
    add_table_caption(doc, text)


def pil_font(size: int, bold=False) -> ImageFont.FreeTypeFont:
    candidates = [
        Path("/System/Library/Fonts/Supplemental/Arial Bold.ttf" if bold else "/System/Library/Fonts/Supplemental/Arial.ttf"),
        Path("/System/Library/Fonts/Supplemental/Times New Roman Bold.ttf" if bold else "/System/Library/Fonts/Supplemental/Times New Roman.ttf"),
    ]
    for path in candidates:
        if path.exists():
            return ImageFont.truetype(str(path), size=size)
    return ImageFont.load_default()


def draw_centered_wrapped(
    draw: ImageDraw.ImageDraw,
    box: tuple[int, int, int, int],
    text: str,
    font: ImageFont.FreeTypeFont,
    fill: str,
    *,
    max_chars: int,
    spacing=5,
) -> None:
    x1, y1, x2, y2 = box
    lines = textwrap.wrap(text, width=max_chars)
    blocks = []
    total_h = 0
    for line in lines:
        bbox = draw.textbbox((0, 0), line, font=font)
        w = bbox[2] - bbox[0]
        h = bbox[3] - bbox[1]
        blocks.append((line, w, h))
        total_h += h
    total_h += spacing * max(0, len(blocks) - 1)
    y = y1 + (y2 - y1 - total_h) / 2
    for line, w, h in blocks:
        x = x1 + (x2 - x1 - w) / 2
        draw.text((x, y), line, font=font, fill=fill)
        y += h + spacing


def rounded_box(
    draw: ImageDraw.ImageDraw,
    box: tuple[int, int, int, int],
    fill: str,
    outline: str,
    radius=24,
    width=3,
) -> None:
    draw.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=width)


def draw_arrow(
    draw: ImageDraw.ImageDraw,
    start: tuple[int, int],
    end: tuple[int, int],
    *,
    color: str,
    width=7,
    head=18,
) -> None:
    draw.line([start, end], fill=color, width=width)
    angle = math.atan2(end[1] - start[1], end[0] - start[0])
    left = (
        end[0] - head * math.cos(angle - math.pi / 6),
        end[1] - head * math.sin(angle - math.pi / 6),
    )
    right = (
        end[0] - head * math.cos(angle + math.pi / 6),
        end[1] - head * math.sin(angle + math.pi / 6),
    )
    draw.polygon([end, left, right], fill=color)


def make_architecture_diagram() -> io.BytesIO:
    img = Image.new("RGB", (1800, 930), "white")
    d = ImageDraw.Draw(img)
    title_font = pil_font(42, bold=True)
    label_font = pil_font(30, bold=True)
    body_font = pil_font(24)
    small_font = pil_font(22)

    d.text((60, 38), "OncoTwin-BRCA reference architecture", font=title_font, fill=f"#{NAVY}")
    boxes = [
        (70, 170, 355, 480, LIGHT_BLUE, BLUE, "1  DATA SOURCES", "METABRIC / TCGA\nclinical + molecular\nTCIA-derived features\nSynthea FHIR events"),
        (420, 170, 705, 480, LIGHT_TEAL, TEAL, "2  INGESTION", "Schema validation\nFHIR mapping\nquality flags\nprovenance + timestamp"),
        (770, 170, 1055, 480, LIGHT_GOLD, GOLD, "3  TWIN STATE", "Versioned patient state\nevent-sourced timeline\nfeature snapshot\nmodel version + audit log"),
        (1120, 170, 1405, 480, "EEF1F3", NAVY, "4  ML + XAI", "Logistic baseline\nXGBoost primary\nprobability calibration\nSHAP + data confidence"),
        (1470, 170, 1740, 480, "E9F4EC", GREEN, "5  DASHBOARD", "Risk trajectory\nfactor explanations\nquality alerts\nresearch-only report"),
    ]
    for x1, y1, x2, y2, fill, outline, heading, body in boxes:
        rounded_box(d, (x1, y1, x2, y2), f"#{fill}", f"#{outline}", radius=26, width=4)
        draw_centered_wrapped(
            d,
            (x1 + 12, y1 + 18, x2 - 12, y1 + 95),
            heading,
            label_font,
            f"#{outline}",
            max_chars=18,
        )
        draw_centered_wrapped(
            d,
            (x1 + 20, y1 + 100, x2 - 20, y2 - 20),
            body,
            body_font,
            f"#{INK}",
            max_chars=22,
            spacing=10,
        )
    for left, right in zip(boxes, boxes[1:]):
        draw_arrow(
            d,
            (left[2] + 8, (left[1] + left[3]) // 2),
            (right[0] - 8, (right[1] + right[3]) // 2),
            color=f"#{NAVY}",
        )

    # Feedback/update loop.
    d.line([(1605, 505), (1605, 590), (900, 590)], fill=f"#{TEAL}", width=7)
    draw_arrow(d, (900, 590), (900, 497), color=f"#{TEAL}", width=7)
    d.text(
        (1050, 605),
        "New observation → validated state update → new prediction",
        font=small_font,
        fill=f"#{TEAL}",
    )

    rounded_box(d, (70, 700, 1740, 850), f"#{LIGHT_RED}", f"#{RED}", radius=22, width=3)
    d.text((100, 723), "SAFETY & GOVERNANCE RAIL", font=label_font, fill=f"#{RED}")
    d.text(
        (100, 777),
        "Retrospective/synthetic data • role-based access • no treatment prescription • uncertainty/data-quality flag • "
        "offline retraining only after validation • auditability",
        font=small_font,
        fill=f"#{INK}",
    )
    stream = io.BytesIO()
    img.save(stream, format="PNG")
    stream.seek(0)
    return stream


def make_update_lifecycle_diagram() -> io.BytesIO:
    img = Image.new("RGB", (1600, 620), "white")
    d = ImageDraw.Draw(img)
    heading_font = pil_font(36, bold=True)
    label_font = pil_font(26, bold=True)
    body_font = pil_font(21)
    d.text((55, 30), "Twin-update lifecycle: continuous state, controlled model change", font=heading_font, fill=f"#{NAVY}")
    stages = [
        ("A", "Receive event", "FHIR Observation,\nreport or demo input", LIGHT_BLUE, BLUE),
        ("B", "Validate", "schema, range,\nmissingness, provenance", LIGHT_TEAL, TEAL),
        ("C", "Update state", "append event and\nrebuild feature snapshot", LIGHT_GOLD, GOLD),
        ("D", "Infer + explain", "calibrated risk,\nSHAP, quality status", "EEF1F3", NAVY),
        ("E", "Persist + display", "version, audit trail,\nrisk trajectory", "E9F4EC", GREEN),
    ]
    x = 55
    for idx, (letter, title, body, fill, line) in enumerate(stages):
        box = (x, 160, x + 260, 445)
        rounded_box(d, box, f"#{fill}", f"#{line}", radius=24, width=4)
        d.ellipse((x + 18, 178, x + 72, 232), fill=f"#{line}")
        draw_centered_wrapped(d, (x + 18, 178, x + 72, 232), letter, label_font, "white", max_chars=1)
        draw_centered_wrapped(d, (x + 30, 220, x + 230, 300), title, label_font, f"#{line}", max_chars=16)
        draw_centered_wrapped(d, (x + 28, 300, x + 232, 420), body, body_font, f"#{INK}", max_chars=20, spacing=7)
        if idx < len(stages) - 1:
            draw_arrow(d, (x + 270, 302), (x + 310, 302), color=f"#{NAVY}", width=6, head=15)
        x += 310
    d.text(
        (120, 500),
        "Model retraining is not part of this per-patient loop. Drift alerts create an offline experiment, "
        "and a new model version is promoted only after validation.",
        font=body_font,
        fill=f"#{RED}",
    )
    stream = io.BytesIO()
    img.save(stream, format="PNG")
    stream.seek(0)
    return stream


def add_doc_image(doc: Document, stream: io.BytesIO, width_inches: float) -> None:
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(3)
    p.paragraph_format.space_after = Pt(2)
    p.add_run().add_picture(stream, width=Inches(width_inches))


def set_doc_styles(doc: Document) -> None:
    section = doc.sections[0]
    section.top_margin = Inches(0.8)
    section.bottom_margin = Inches(0.75)
    section.left_margin = Inches(0.9)
    section.right_margin = Inches(0.9)
    section.header_distance = Inches(0.3)
    section.footer_distance = Inches(0.35)
    section.different_first_page_header_footer = True

    normal = doc.styles["Normal"]
    normal.font.name = "Times New Roman"
    normal._element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")
    normal.font.size = Pt(12)
    normal.paragraph_format.line_spacing = 1.5
    normal.paragraph_format.space_after = Pt(6)
    normal.paragraph_format.widow_control = True

    for level, size in ((1, 16), (2, 14), (3, 12)):
        style = doc.styles[f"Heading {level}"]
        style.font.name = "Times New Roman"
        style._element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")
        style.font.size = Pt(size)
        style.font.bold = True
        style.font.color.rgb = docx_rgb(NAVY if level == 1 else TEAL)
        style.paragraph_format.space_before = Pt(10 if level == 1 else 7)
        style.paragraph_format.space_after = Pt(5)
        style.paragraph_format.keep_with_next = True
        style.paragraph_format.line_spacing = 1.0

    for style_name in ("List Bullet", "List Bullet 2", "List Number"):
        style = doc.styles[style_name]
        style.font.name = "Times New Roman"
        style._element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")
        style.font.size = Pt(12)

    # Header and page number for all but the first page.
    header = section.header
    hp = header.paragraphs[0]
    hp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    hr = hp.add_run(f"Project Synopsis  |  {SHORT_TITLE}")
    set_run_font(hr, size=9, color=MUTED)
    footer = section.footer
    add_page_number(footer.paragraphs[0])


def get_template_logos(prs: Presentation) -> tuple[io.BytesIO | None, io.BytesIO | None]:
    pictures = [
        shape
        for shape in prs.slides[0].shapes
        if shape.shape_type == MSO_SHAPE_TYPE.PICTURE
    ]
    if len(pictures) < 2:
        return None, None
    streams = []
    for shape in pictures[:2]:
        stream = io.BytesIO(shape.image.blob)
        stream.seek(0)
        streams.append(stream)
    return streams[0], streams[1]


def add_cover_page(doc: Document, logos: tuple[io.BytesIO | None, io.BytesIO | None]) -> None:
    logo_left, logo_right = logos
    top = doc.add_table(rows=1, cols=2)
    top.alignment = WD_TABLE_ALIGNMENT.CENTER
    top.autofit = False
    for cell in top.rows[0].cells:
        cell.width = Inches(3.25)
        cell._tc.get_or_add_tcPr().append(OxmlElement("w:tcBorders"))
    if logo_left:
        p = top.cell(0, 0).paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p.add_run().add_picture(logo_left, width=Inches(0.8))
    if logo_right:
        p = top.cell(0, 1).paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        p.add_run().add_picture(logo_right, width=Inches(1.6))

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(2)
    r = p.add_run("DEPARTMENT OF COMPUTER SCIENCE & ENGINEERING (AI)")
    set_run_font(r, size=14, bold=True, color=NAVY)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(3)
    r = p.add_run(f"Project ID: {PROJECT_ID}")
    set_run_font(r, size=12, bold=True, color=TEAL)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(5)
    p.paragraph_format.space_after = Pt(0)
    r = p.add_run("PROJECT SYNOPSIS")
    set_run_font(r, size=24, bold=True, color=NAVY)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(0)
    r = p.add_run("on")
    set_run_font(r, size=12, italic=True, color=MUTED)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(2)
    p.paragraph_format.space_after = Pt(8)
    r = p.add_run(PROJECT_TITLE)
    set_run_font(r, size=19, bold=True, color=INK)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(0)
    r = p.add_run("Submitted in Partial Fulfilment of the Requirement for the Degree of")
    set_run_font(r, size=11)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(0)
    r = p.add_run("BACHELOR OF TECHNOLOGY")
    set_run_font(r, size=13, bold=True, color=NAVY)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(8)
    r = p.add_run("in Computer Science and Engineering (Artificial Intelligence)")
    set_run_font(r, size=12, bold=True)

    info = doc.add_table(rows=1, cols=2)
    info.style = "Table Grid"
    info.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_cell_shading(info.cell(0, 0), LIGHT_BLUE)
    set_cell_shading(info.cell(0, 1), LIGHT_GOLD)
    set_table_cell_text(
        info.cell(0, 0),
        "PRESENTED BY\n\n"
        + "\n".join(f"{idx}. {name}  ({roll})" for idx, (name, roll) in enumerate(STUDENTS, 1)),
        size=10,
        bold=False,
        color=INK,
    )
    set_table_cell_text(
        info.cell(0, 1),
        "UNDER THE SUPERVISION OF\n\n"
        f"{SUPERVISOR}\n{SUPERVISOR_DESIGNATION}\nDepartment of CSE (AI)",
        size=10,
        bold=False,
        color=INK,
    )

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(12)
    p.paragraph_format.space_after = Pt(0)
    r = p.add_run("ABES INSTITUTE OF TECHNOLOGY, GHAZIABAD")
    set_run_font(r, size=13, bold=True, color=NAVY)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(0)
    r = p.add_run("Affiliated to Dr. A.P.J. Abdul Kalam Technical University, Uttar Pradesh, Lucknow")
    set_run_font(r, size=10.5)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(5)
    r = p.add_run("ODD SEMESTER, SESSION 2026–27")
    set_run_font(r, size=12, bold=True, color=TEAL)

    doc.add_page_break()


ABSTRACT = (
    "A healthcare digital twin should do more than produce a one-time prediction: it should maintain an "
    "individualized, versioned state that changes when new observations arrive. Existing cancer-AI prototypes "
    "often analyse static cohorts, provide opaque risk scores, or propose treatment recommendations without the "
    "longitudinal data and clinical validation needed for safe use. This synopsis proposes OncoTwin-BRCA, a "
    "research-only software prototype for monitoring five-year breast-cancer recurrence risk. The model-development "
    "dataset will combine curated clinical and selected molecular variables from METABRIC/TCGA-BRCA; an optional "
    "TCIA imaging-derived feature channel will be included only when patient linkage and sample size are adequate. "
    "Synthetic FHIR R4 records from Synthea will demonstrate time-stamped updates without exposing personal health "
    "information. A baseline regularized logistic-regression model and an XGBoost model will be compared, followed "
    "by probability calibration, data-quality checks, and SHAP explanations. An event-sourced twin store will preserve "
    "each state, prediction, model version, and audit record. A web dashboard will show risk trajectories, important "
    "factors, confidence and missing-data warnings. Evaluation will use patient-level splits, discrimination, "
    "calibration, subgroup, latency, reproducibility, security, and software-testing criteria. The expected outcome "
    "is an implementable demonstration of how standards-based data integration, explainable machine learning, and "
    "traceable software architecture can support transparent longitudinal cancer-risk research. It is not a medical "
    "device and will not prescribe treatment."
)


def add_abstract_and_front_matter(doc: Document) -> None:
    add_doc_heading(doc, "ABSTRACT", 1)
    p = doc.add_paragraph()
    p.style = doc.styles["Normal"]
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    r = p.add_run(ABSTRACT)
    set_run_font(r)
    p.paragraph_format.line_spacing = 1.5

    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(5)
    r = p.add_run("Keywords: ")
    set_run_font(r, bold=True, color=TEAL)
    r = p.add_run(
        "digital twin; breast cancer; recurrence-risk prediction; explainable AI; SHAP; FHIR; "
        "probability calibration; software engineering"
    )
    set_run_font(r, italic=True)

    doc.add_page_break()
    add_doc_heading(doc, "Project at a Glance", 1)
    rows = [
        ("Use case", "Research-only monitoring of five-year recurrence risk after breast-cancer diagnosis"),
        ("Primary users", "Student researchers and evaluators; a clinician persona is used only for interface requirements"),
        ("Core data", "METABRIC/TCGA-BRCA clinical + selected molecular variables; Synthea FHIR R4 for longitudinal demo"),
        ("Primary model", "Calibrated XGBoost, benchmarked against regularized logistic regression"),
        ("Core software", "Versioned twin state, event timeline, model service, SHAP explanations, web dashboard and audit log"),
        ("Explicit non-goal", "No diagnosis, treatment prescription, causal treatment-effect estimate, or real hospital deployment"),
    ]
    table = doc.add_table(rows=1, cols=2)
    table.cell(0, 0).text = "Item"
    table.cell(0, 1).text = "Decision"
    for item, decision in rows:
        cells = table.add_row().cells
        set_table_cell_text(cells[0], item, size=10, bold=True, color=TEAL)
        set_table_cell_text(cells[1], decision, size=10)
    style_doc_table(table, widths=(1.5, 5.6), font_size=10)
    add_table_caption(doc, "Table 1. Project scope summary.")
    add_doc_heading(doc, "Synopsis Evidence Status", 2)
    add_body_paragraph(
        doc,
        "This document is a proposal. Dataset sizes, cohort flow and model metrics will be reported only after the "
        "reproducible pipeline has been executed. Any numeric performance threshold in the methodology is an engineering "
        "target, not an achieved result or clinical claim.",
    )

    doc.add_page_break()
    add_doc_heading(doc, "TABLE OF CONTENTS", 1)
    toc_rows = [
        ("Abstract", "2"),
        ("Project at a Glance", "3"),
        ("Table of Contents", "4"),
        ("List of Abbreviations", "5"),
        ("1. Introduction", "6"),
        ("2. Related Works / Literature Survey", "8"),
        ("3. Problem Statement and Objectives", "10"),
        ("4. Proposed Methodology", "13"),
        ("5. Conclusion", "21"),
        ("6. References", "22"),
    ]
    toc = doc.add_table(rows=1, cols=2)
    toc.cell(0, 0).text = "Section"
    toc.cell(0, 1).text = "Page"
    for label, page in toc_rows:
        row = toc.add_row().cells
        set_table_cell_text(row[0], label, size=11)
        set_table_cell_text(row[1], page, size=11, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER)
    style_doc_table(toc, widths=(6.2, 0.8), font_size=11)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run("Page numbers are finalized against the submitted PDF; update the Word TOC if content is edited.")
    set_run_font(r, size=9.5, italic=True, color=MUTED)

    add_doc_heading(doc, "List of Figures", 2)
    for item in [
        "Figure 1. Conceptual distinction between a static predictor and a patient digital twin.",
        "Figure 2. OncoTwin-BRCA reference architecture.",
        "Figure 3. Twin-update lifecycle.",
    ]:
        add_body_paragraph(doc, item, space_after=0, size=10)

    add_doc_heading(doc, "List of Tables", 2)
    for item in [
        "Table 1. Project scope summary.",
        "Table 2. Abbreviations.",
        "Table 3. Literature comparison.",
        "Table 4. Research-gap capability matrix.",
        "Table 5. Functional requirements.",
        "Table 6. Non-functional requirements.",
        "Table 7. Data-source plan.",
        "Table 8. Predictive-model design plan.",
        "Table 9. Technology stack.",
        "Table 10. Model and system evaluation plan.",
        "Table 11. Test strategy.",
        "Table 12. Project schedule.",
        "Table 13. Risk register.",
    ]:
        add_body_paragraph(doc, item, space_after=0, size=10)

    doc.add_page_break()
    add_doc_heading(doc, "LIST OF ABBREVIATIONS", 1)
    abbrev = [
        ("AI", "Artificial Intelligence"),
        ("API", "Application Programming Interface"),
        ("AUPRC", "Area Under the Precision–Recall Curve"),
        ("AUROC", "Area Under the Receiver Operating Characteristic Curve"),
        ("BRCA", "Breast Cancer / Breast Invasive Carcinoma context"),
        ("ECE", "Expected Calibration Error"),
        ("EHR", "Electronic Health Record"),
        ("FHIR", "Fast Healthcare Interoperability Resources"),
        ("ML", "Machine Learning"),
        ("PHI", "Protected / Personal Health Information"),
        ("SHAP", "SHapley Additive exPlanations"),
        ("TCGA", "The Cancer Genome Atlas"),
        ("TCIA", "The Cancer Imaging Archive"),
        ("UI", "User Interface"),
    ]
    table = doc.add_table(rows=1, cols=2)
    table.cell(0, 0).text = "Term"
    table.cell(0, 1).text = "Meaning"
    for term, meaning in abbrev:
        row = table.add_row().cells
        set_table_cell_text(row[0], term, size=10.5, bold=True, color=TEAL)
        set_table_cell_text(row[1], meaning, size=10.5)
    style_doc_table(table, widths=(1.3, 5.7), font_size=10.5)
    add_table_caption(doc, "Table 2. Abbreviations used in the synopsis.")


def add_introduction(doc: Document) -> None:
    add_doc_heading(doc, "1. INTRODUCTION", 1, page_break=True)
    add_doc_heading(doc, "1.1 Background", 2)
    add_body_paragraph(
        doc,
        "Breast cancer is heterogeneous: patients with similar clinical presentations may have different molecular "
        "subtypes, responses and outcomes. Large public programmes such as TCGA and METABRIC demonstrate the value "
        "of integrating clinical and molecular information, but their data are commonly analysed as fixed research "
        "tables. Clinical follow-up, in contrast, is a sequence of dated observations, reports and decisions. A "
        "software system intended to support longitudinal reasoning must preserve that sequence, show how the current "
        "patient state was derived and make every prediction traceable to data and model versions.",
    )
    add_body_paragraph(
        doc,
        "Digital-twin research provides a suitable architectural idea. NASEM defines a digital twin as a system that "
        "couples a computational representation with a physical counterpart and dynamically updates it through data "
        "flows. Healthcare reviews add that a useful patient twin should be individualized, interconnected, interactive, "
        "informative and impactful. These definitions also expose a common misuse: a dashboard around a static classifier "
        "is not, by itself, a digital twin.",
    )

    add_doc_heading(doc, "1.2 Static Predictor versus Patient Digital Twin", 2)
    table = doc.add_table(rows=1, cols=3)
    for idx, title in enumerate(("Dimension", "Static prediction application", "OncoTwin-BRCA digital-twin prototype")):
        table.cell(0, idx).text = title
    comparisons = [
        ("Patient representation", "One feature row", "Versioned state reconstructed from dated events"),
        ("Update behaviour", "Manual re-entry / batch rerun", "Validated event updates state and triggers a new inference"),
        ("Output", "Single score", "Risk trajectory + calibrated probability + explanation + data-quality status"),
        ("Traceability", "Often incomplete", "Input snapshot, model version, timestamp and audit record"),
        ("Model change", "Ad hoc", "Offline experiment and validation gate; never per-patient online retraining"),
        ("Clinical status", "May be ambiguous", "Research-only; no diagnosis or treatment prescription"),
    ]
    for row_data in comparisons:
        row = table.add_row().cells
        for idx, value in enumerate(row_data):
            set_table_cell_text(row[idx], value, size=9.5, bold=(idx == 0), color=TEAL if idx == 0 else INK)
    style_doc_table(table, widths=(1.6, 2.6, 3.1), font_size=9.5)
    add_figure_caption(doc, "Figure 1. Conceptual distinction between a static predictor and the proposed twin.")

    add_doc_heading(doc, "1.3 Domain Selection and Rationale", 2)
    add_body_paragraph(
        doc,
        "The original concept covered early prediction and treatment recommendations for multiple cancers using "
        "imaging, genomics, laboratory reports and clinical notes. That scope would require prospective multi-institutional "
        "data, causal treatment-effect modelling, medical-device controls and clinical validation—well beyond a final-year "
        "software project. The proposed scope therefore selects one cancer and one measurable endpoint: five-year "
        "recurrence risk after breast-cancer diagnosis. This permits a meaningful dataset, testable software and an honest "
        "evaluation without presenting research output as medical advice.",
    )

    add_doc_heading(doc, "1.4 Scope", 2)
    add_bullets(
        doc,
        [
            "In scope: retrospective public data, a synthetic longitudinal demonstration, patient-level data validation, a persistent twin state, recurrence-risk prediction, probability calibration, SHAP explanations, data-quality warnings, an audit trail and a responsive web dashboard.",
            "Optional scope: imaging-derived features from the TCGA-BRCA collection when a sufficiently linked patient subset is available. Missing modalities will be represented explicitly rather than silently imputed as if observed.",
            "Out of scope: autonomous diagnosis, treatment selection, drug-dose recommendation, causal claims, real EHR deployment, real-time wearable ingestion, prospective clinical testing and regulatory approval.",
        ],
    )

    add_doc_heading(doc, "1.5 Significance to Software Engineering", 2)
    add_body_paragraph(
        doc,
        "The project is evaluated as an engineered system, not only as a model notebook. It requires requirements "
        "analysis, interoperable data contracts, provenance, event-driven state changes, versioned APIs, reproducible "
        "model packaging, security controls, automated tests, human-centred explanations and deployment documentation. "
        "This combination makes the project suitable for a final-year CSE (AI) team while retaining a clear research question.",
    )


def add_literature_review(doc: Document) -> None:
    add_doc_heading(doc, "2. RELATED WORKS / LITERATURE SURVEY", 1, page_break=True)
    add_doc_heading(doc, "2.1 Review Strategy", 2)
    add_body_paragraph(
        doc,
        "The review prioritised peer-reviewed articles, consensus reports, official data repositories and standards. "
        "Search concepts included health digital twin, oncology digital twin, multimodal breast-cancer data, explainable "
        "machine learning, calibrated risk prediction, concept drift, clinical-prediction reporting and FHIR. Sources were "
        "selected for direct relevance to the proposed architecture, dataset or evaluation plan; invented placeholder "
        "citations from the initial material were excluded.",
    )

    add_doc_heading(doc, "2.2 Digital Twins in Health and Oncology", 2)
    add_body_paragraph(
        doc,
        "Venkatesh, Raza and Kvedar (2022) describe health digital twins as virtual patient representations generated "
        "from multimodal population and patient data with real-time updates. Their analysis identifies data integration, "
        "governance and implementation as translation barriers. Katsoulakis et al. (2024) further distinguish a twin from "
        "a simple model through a physical entity, a virtual representation and an updating connection, and characterize "
        "health twins through five qualities: individualized, interconnected, interactive, informative and impactful.",
    )
    add_body_paragraph(
        doc,
        "Laubenbacher et al. (2024) report that medical digital-twin work is most advanced in oncology and cardiology but "
        "still faces data-integration and privacy challenges. Asghar and Chung (2025) focus on personalized oncology and "
        "emphasize models that evolve with new inputs and integrate molecular information. These sources support the "
        "direction of the project but are broad reviews or perspectives; they do not provide a small, reproducible software "
        "reference implementation for a student team.",
    )

    add_doc_heading(doc, "2.3 Data, Explainability and Evaluation Foundations", 2)
    add_body_paragraph(
        doc,
        "TCGA's breast-cancer analysis integrated DNA copy number, methylation, exome, mRNA, microRNA and protein platforms "
        "and demonstrated four major molecular classes. METABRIC analysed approximately 2,000 tumours with long-term "
        "follow-up and discovered molecular subgroups with distinct outcomes. These cohorts justify a clinical–molecular "
        "risk model, while their retrospective structure and missing longitudinal event streams limit claims of a complete "
        "clinical twin.",
    )
    add_body_paragraph(
        doc,
        "Lundberg and Lee (2017) introduced SHAP as a unified additive feature-attribution framework. SHAP can explain "
        "which observed variables move an individual prediction relative to a model baseline, but it does not establish "
        "causality. Guo et al. (2017) show why confidence calibration must be evaluated separately from classification "
        "accuracy. Collins et al. (2024) extend transparent reporting guidance to both regression and machine-learning "
        "prediction models, with emphasis on data, validation, subgroup performance, openness and limitations.",
    )

    add_doc_heading(doc, "2.4 Comparative Review", 2)
    rows = [
        (
            "Venkatesh et al. (2022)",
            "Health-DT computation, implementation and regulation",
            "Multimodal patient + population data; updates and perturbation",
            "Conceptual editorial; no evaluated reference architecture",
        ),
        (
            "Katsoulakis et al. (2024)",
            "Scoping review of digital twins for health",
            "Clear DT components and the five ‘I’ qualities",
            "Field remains early; heterogeneous definitions and evidence",
        ),
        (
            "Laubenbacher et al. (2024)",
            "State of medical DTs, especially oncology/cardiology",
            "Highlights modelling potential and integration/privacy barriers",
            "Perspective, not a deployable student-scale system",
        ),
        (
            "Asghar & Chung (2025)",
            "Personalized-oncology digital twins",
            "Evolving models, molecular integration and response simulation",
            "High-level vision; clinical validation and scale remain open",
        ),
        (
            "TCGA Network (2012)",
            "Multiplatform molecular portraits of breast tumours",
            "Demonstrates value of multimodal molecular integration",
            "Static cohort; not a stateful longitudinal application",
        ),
        (
            "Curtis et al. (2012)",
            "METABRIC genomic/transcriptomic taxonomy",
            "Large cohort with long-term outcome information",
            "Retrospective data; limited event-by-event follow-up",
        ),
        (
            "Lundberg & Lee (2017)",
            "Local and global explanation using SHAP",
            "Consistent additive feature attribution",
            "Explains model behaviour, not clinical causality or safety",
        ),
        (
            "Collins et al. (2024)",
            "TRIPOD+AI reporting guideline",
            "Transparent data, validation, subgroup and limitation reporting",
            "Reporting standard; does not define system architecture",
        ),
    ]
    table = doc.add_table(rows=1, cols=4)
    for idx, title in enumerate(("Source", "Focus", "Relevant contribution", "Limitation / gap")):
        table.cell(0, idx).text = title
    for row_data in rows:
        cells = table.add_row().cells
        for idx, value in enumerate(row_data):
            set_table_cell_text(cells[idx], value, size=8.5, bold=(idx == 0), color=TEAL if idx == 0 else INK)
    style_doc_table(table, widths=(1.25, 1.65, 2.2, 2.2), font_size=8.5)
    add_table_caption(doc, "Table 3. Comparison of literature directly informing the project.")

    add_doc_heading(doc, "2.5 Synthesis", 2)
    add_body_paragraph(
        doc,
        "The literature supports five independent building blocks—multimodal cohorts, dynamically updated virtual "
        "representations, explainable prediction, calibrated uncertainty and transparent reporting—but rarely combines "
        "them in an auditable, student-scale software system. The proposed contribution is therefore integration and "
        "engineering discipline rather than a claim of a new clinical algorithm. The project will demonstrate a minimum "
        "viable digital twin: individualized state, temporal updates, a predictive capability, explanation, confidence, "
        "provenance and a human-facing interface.",
    )


def add_problem_and_objectives(doc: Document) -> None:
    add_doc_heading(doc, "3. PROBLEM STATEMENT AND OBJECTIVES", 1, page_break=True)
    add_doc_heading(doc, "3.1 Problem Statement", 2)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.left_indent = Inches(0.35)
    p.paragraph_format.right_indent = Inches(0.35)
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.space_after = Pt(8)
    p_pr = p._p.get_or_add_pPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:fill"), LIGHT_GOLD)
    p_pr.append(shd)
    r = p.add_run(
        "How can a final-year software prototype maintain a traceable, continuously updated virtual state for a "
        "breast-cancer patient and produce explainable, calibrated recurrence-risk estimates from heterogeneous public "
        "and synthetic data—without presenting those estimates as clinical diagnosis or treatment advice?"
    )
    set_run_font(r, size=12, bold=True, color=NAVY)

    add_doc_heading(doc, "3.2 Identified Gaps", 2)
    gap_rows = [
        ("Persistent patient state", "Many ML demos recompute from a form and do not preserve state history."),
        ("Temporal update path", "Longitudinal changes, provenance and state reconstruction are often absent."),
        ("Modality-aware missingness", "Available modalities differ by patient; naive fusion can bias the model."),
        ("Trustworthy probability", "A high AUROC does not guarantee well-calibrated individual risk."),
        ("Explanation boundaries", "Feature importance is often presented as causal or clinically actionable."),
        ("Software assurance", "Model papers rarely include API contracts, auditability, security and integration tests."),
        ("Scope safety", "Prototype ‘treatment recommendation’ claims exceed evidence in public retrospective datasets."),
    ]
    add_bullets(doc, [f"{name}: {gap}" for name, gap in gap_rows])

    add_doc_heading(doc, "3.3 Research Questions", 2)
    add_numbered(
        doc,
        [
            "Can an event-sourced twin state be updated reproducibly from FHIR-like clinical events while preserving data and model provenance?",
            "Does a calibrated XGBoost model improve discrimination and calibration over a regularized logistic-regression baseline for five-year recurrence risk?",
            "Can local SHAP explanations, missing-data indicators and uncertainty labels make each prediction inspectable without implying causality?",
            "Can the complete prototype meet defined requirements for latency, reproducibility, security and automated testing on student-scale hardware?",
        ],
    )

    add_doc_heading(doc, "3.4 Objectives", 2)
    objectives = [
        ("O1", "Design a canonical patient/tumour schema and adapters for curated cohort data and FHIR R4 demo events."),
        ("O2", "Implement a versioned twin store that can reconstruct patient state at any recorded time."),
        ("O3", "Develop and compare a transparent baseline with a calibrated tree-boosting model for five-year recurrence risk."),
        ("O4", "Generate patient-level SHAP explanations, calibration/confidence information and explicit data-quality warnings."),
        ("O5", "Build an API and dashboard showing timeline, current risk, trend, factors, provenance and a research-only report."),
        ("O6", "Evaluate model behaviour, subgroup performance and software quality using a preregistered, reproducible test plan."),
    ]
    table = doc.add_table(rows=1, cols=2)
    table.cell(0, 0).text = "ID"
    table.cell(0, 1).text = "Measurable objective"
    for ident, objective in objectives:
        row = table.add_row().cells
        set_table_cell_text(row[0], ident, size=10, bold=True, color=TEAL, align=WD_ALIGN_PARAGRAPH.CENTER)
        set_table_cell_text(row[1], objective, size=10)
    style_doc_table(table, widths=(0.6, 6.4), font_size=10)

    add_doc_heading(doc, "3.5 Research-Gap Capability Matrix", 2)
    rows = [
        ("Versioned patient state", "No", "Partial", "Yes"),
        ("Event-driven update", "No", "Conceptual", "Yes"),
        ("Clinical + selected molecular data", "Partial", "Expected", "Yes"),
        ("Calibrated probability + data confidence", "Rare", "Recommended", "Required"),
        ("Patient explanation with limits", "Optional", "Recommended", "Required"),
        ("Audit trail and model version", "Rare", "Recommended", "Required"),
        ("FHIR-like demonstration", "Rare", "Recommended", "Yes"),
        ("Treatment prescription", "Sometimes overclaimed", "Future clinical aim", "Explicitly excluded"),
    ]
    table = doc.add_table(rows=1, cols=4)
    for idx, title in enumerate(("Capability", "Typical static AI demo", "Health-DT literature", "OncoTwin-BRCA")):
        table.cell(0, idx).text = title
    for row_data in rows:
        cells = table.add_row().cells
        for idx, value in enumerate(row_data):
            set_table_cell_text(
                cells[idx],
                value,
                size=8.8,
                bold=(idx == 0 or idx == 3),
                color=TEAL if idx in (0, 3) else INK,
                align=WD_ALIGN_PARAGRAPH.CENTER if idx > 0 else WD_ALIGN_PARAGRAPH.LEFT,
            )
    style_doc_table(table, widths=(2.0, 1.65, 1.65, 1.65), font_size=8.8)
    add_table_caption(doc, "Table 4. Capability-level research gap and proposed contribution.")

    add_doc_heading(doc, "3.6 Functional Requirements", 2)
    functional = [
        ("FR-01", "Import curated CSV/JSON cohort records and validate required fields.", "Must"),
        ("FR-02", "Accept synthetic FHIR R4 Patient, Condition, Observation and DiagnosticReport events.", "Must"),
        ("FR-03", "Store immutable events and derive a versioned current twin state.", "Must"),
        ("FR-04", "Generate a calibrated recurrence-risk probability using a registered model version.", "Must"),
        ("FR-05", "Display risk history, top SHAP factors, missingness and input provenance.", "Must"),
        ("FR-06", "Export a research-only summary that contains limitations and an audit identifier.", "Should"),
        ("FR-07", "Support an optional imaging-derived feature vector with an explicit modality mask.", "Could"),
        ("FR-08", "Raise a drift/data-quality alert; do not automatically retrain or replace the model.", "Must"),
    ]
    table = doc.add_table(rows=1, cols=3)
    for idx, title in enumerate(("ID", "Requirement", "Priority")):
        table.cell(0, idx).text = title
    for row_data in functional:
        cells = table.add_row().cells
        for idx, value in enumerate(row_data):
            set_table_cell_text(cells[idx], value, size=9.3, bold=(idx == 0), color=TEAL if idx == 0 else INK)
    style_doc_table(table, widths=(0.8, 5.4, 0.8), font_size=9.3)
    add_table_caption(doc, "Table 5. Functional requirements using MoSCoW priority.")

    add_doc_heading(doc, "3.7 Non-Functional Requirements", 2)
    nonfunctional = [
        ("NFR-01 Reproducibility", "Fixed seeds, environment lock file, dataset checksum and versioned pipeline.", "Same inputs/model reproduce the stored probability within 1e-6."),
        ("NFR-02 Performance", "Interactive inference on student hardware.", "p95 API latency below 2 seconds for one patient, excluding first model load."),
        ("NFR-03 Security", "No real PHI; authentication, least privilege and safe logging.", "Automated secret scan; no identifiers in logs or exported demo reports."),
        ("NFR-04 Reliability", "Graceful handling of missing/invalid inputs.", "No silent failure; response contains machine-readable quality status."),
        ("NFR-05 Testability", "Layered unit, integration, contract and UI tests.", "At least 80% coverage for core API/twin-state modules."),
        ("NFR-06 Usability", "Risk, explanation and limitations readable at a glance.", "Five representative users complete defined demo tasks without critical error."),
    ]
    table = doc.add_table(rows=1, cols=3)
    for idx, title in enumerate(("Quality", "Design response", "Acceptance criterion")):
        table.cell(0, idx).text = title
    for row_data in nonfunctional:
        cells = table.add_row().cells
        for idx, value in enumerate(row_data):
            set_table_cell_text(cells[idx], value, size=8.8, bold=(idx == 0), color=TEAL if idx == 0 else INK)
    style_doc_table(table, widths=(1.45, 2.65, 2.9), font_size=8.8)
    add_table_caption(doc, "Table 6. Non-functional requirements and measurable acceptance criteria.")


def add_methodology(doc: Document) -> None:
    add_doc_heading(doc, "4. PROPOSED METHODOLOGY", 1, page_break=True)
    add_doc_heading(doc, "4.1 Methodological Principles", 2)
    add_bullets(
        doc,
        [
            "Fit for purpose: the prototype is designed for research demonstration, not clinical deployment.",
            "Baseline first: compare any complex model against an interpretable regularized logistic-regression baseline.",
            "Patient-level separation: no patient or derived record may occur across training and evaluation partitions.",
            "State update is not model retraining: new patient events refresh the twin and inference; the population model changes only through an offline, validated release.",
            "Uncertainty and data quality are outputs: every prediction must carry calibration/confidence and missingness information.",
            "Explain model behaviour, not biology: SHAP values will be labelled non-causal.",
            "Trace everything: datasets, transformations, feature snapshots, code, models and predictions are versioned.",
        ],
    )

    add_doc_heading(doc, "4.2 System Architecture", 2)
    add_doc_image(doc, make_architecture_diagram(), 7.0)
    add_figure_caption(doc, "Figure 2. OncoTwin-BRCA reference architecture and governance rail.")
    add_body_paragraph(
        doc,
        "The architecture separates ingestion, twin state, inference and presentation. This permits unit testing and "
        "replacement of one component without invalidating the entire system. The twin store is the authoritative record "
        "of patient events and derived feature snapshots; the model service is stateless with respect to the patient and "
        "receives a validated snapshot plus model identifier.",
    )

    add_doc_heading(doc, "4.3 Data-Source Plan", 2)
    data_rows = [
        (
            "METABRIC via cBioPortal",
            "Clinical, pathology, selected molecular features and follow-up",
            "Primary model-development cohort for five-year recurrence label",
            "Retrospective; missing variables; cohort-specific practice patterns",
        ),
        (
            "TCGA-BRCA via NCI GDC",
            "Clinical and multiplatform molecular data",
            "External/secondary analysis where endpoint mapping permits",
            "Different feature/endpoint definitions; harmonization required",
        ),
        (
            "TCIA TCGA-BRCA",
            "Breast imaging linked to a subset of TCGA cases",
            "Optional imaging-derived feature proof of concept",
            "Small linked subset; not mandatory for minimum viable product",
        ),
        (
            "Synthea",
            "Synthetic longitudinal records in FHIR R4",
            "API, state-update, timeline, privacy and demo testing",
            "Synthetic trajectories are not evidence of clinical performance",
        ),
    ]
    table = doc.add_table(rows=1, cols=4)
    for idx, title in enumerate(("Source", "Modalities", "Planned use", "Known limitation")):
        table.cell(0, idx).text = title
    for row_data in data_rows:
        cells = table.add_row().cells
        for idx, value in enumerate(row_data):
            set_table_cell_text(cells[idx], value, size=8.5, bold=(idx == 0), color=TEAL if idx == 0 else INK)
    style_doc_table(table, widths=(1.3, 1.8, 2.1, 1.9), font_size=8.5)
    add_table_caption(doc, "Table 7. Data sources, role and limitations.")

    add_doc_heading(doc, "4.4 Canonical Twin State and Event Model", 2)
    add_body_paragraph(
        doc,
        "Each demo patient is represented by an internal pseudonymous twin identifier. Source records are converted "
        "to canonical events containing event_id, twin_id, event_type, effective_time, received_time, source, provenance, "
        "payload, quality_status and schema_version. The current twin state is a deterministic projection of ordered valid "
        "events. A feature snapshot adds feature values, missingness mask, transformation version and snapshot timestamp.",
    )
    add_bullets(
        doc,
        [
            "Patient context: age band, menopausal status and non-identifying demographic fields.",
            "Tumour context: size, grade, stage, nodal status, ER/PR/HER2 status and molecular subtype where available.",
            "Selected molecular context: a predeclared small biomarker/gene panel or dimension-reduced components fitted only on training data.",
            "Optional imaging context: externally extracted radiomic summary features, never raw images in the minimum viable web application.",
            "Prediction record: probability, threshold class, calibration method, model version, explanation payload, quality status and audit ID.",
        ],
    )

    add_doc_heading(doc, "4.5 Twin-Update Lifecycle", 2)
    add_doc_image(doc, make_update_lifecycle_diagram(), 7.0)
    add_figure_caption(doc, "Figure 3. Continuous patient-state update with controlled, offline model change.")

    add_doc_heading(doc, "4.6 Data Preparation", 2)
    add_numbered(
        doc,
        [
            "Create a data dictionary before modelling. Map endpoint, predictor, allowed range, unit, timestamp meaning and provenance for every field.",
            "Define the primary endpoint as recurrence within five years using documented recurrence status and follow-up time. Exclude patients without sufficient label information; report the exact cohort flow.",
            "Remove direct identifiers, duplicates and impossible values. Keep missingness indicators because absence of a test can carry workflow information.",
            "Split by patient before fitting any imputer, encoder, scaler, selector or molecular dimension-reduction step.",
            "Use median/mode imputation within a reproducible pipeline for the baseline. Compare with a tree model that can handle sparse inputs; never infer unavailable modalities as observed.",
            "Address imbalance using class weights and threshold selection on validation data. Synthetic oversampling, if tested, will be confined to the training partition and reported separately.",
            "Record dataset checksums and generate a cohort-flow table, class balance, missingness map and subgroup distribution.",
        ],
    )

    add_doc_heading(doc, "4.7 Predictive Modelling", 2)
    add_body_paragraph(
        doc,
        "Two prespecified model families avoid an open-ended ‘algorithm shopping’ exercise. The baseline will be L2-regularized "
        "logistic regression because its coefficients and behaviour are comparatively transparent. XGBoost is the primary "
        "non-linear candidate because it performs strongly on heterogeneous tabular data, supports sparse inputs and is "
        "practical on student hardware. Hyperparameters will be tuned only on training/validation data using a small search "
        "space. The final evaluation partition remains untouched until the pipeline is frozen.",
    )
    model_rows = [
        ("Endpoint", "Five-year recurrence (binary); time and status definitions frozen in the data dictionary"),
        ("Baseline", "L2-regularized logistic regression with standardized numeric and encoded categorical variables"),
        ("Primary candidate", "XGBoost with class weighting, limited depth and early stopping"),
        ("Optional modality experiment", "Late fusion of clinical–molecular and imaging-derived scores only if linked sample size is adequate"),
        ("Calibration", "Platt scaling or isotonic regression selected on validation data; calibration never fit on the test set"),
        ("Threshold", "Chosen on validation data for a documented sensitivity/specificity trade-off; probability remains primary output"),
        ("Model registry", "Model ID, data version, code commit, feature schema, metrics, limitations and approval status"),
    ]
    table = doc.add_table(rows=1, cols=2)
    table.cell(0, 0).text = "Element"
    table.cell(0, 1).text = "Plan"
    for left, right in model_rows:
        row = table.add_row().cells
        set_table_cell_text(row[0], left, size=9.3, bold=True, color=TEAL)
        set_table_cell_text(row[1], right, size=9.3)
    style_doc_table(table, widths=(1.45, 5.55), font_size=9.3)
    add_table_caption(doc, "Table 8. Predictive-model design plan.")

    add_doc_heading(doc, "4.8 Explainability, Confidence and What-if Analysis", 2)
    add_body_paragraph(
        doc,
        "The dashboard will show global feature importance for model understanding and local SHAP values for a selected "
        "prediction. The interface will phrase them as ‘factors that moved this model output’ rather than biological causes. "
        "A data-completeness indicator, out-of-range checks and an out-of-distribution distance flag will accompany the "
        "calibrated probability. A limited what-if panel may allow changing clearly labelled model inputs to observe model "
        "sensitivity; it will exclude medication changes and state that the result is not a causal treatment estimate.",
    )

    add_doc_heading(doc, "4.9 API and Dashboard Modules", 2)
    add_bullets(
        doc,
        [
            "Cohort pipeline: reproducible extraction, validation, transformation and model-training commands.",
            "Twin service: event append, state reconstruction, feature snapshot and audit query.",
            "Prediction service: schema-validated inference, calibration, SHAP payload and quality status.",
            "Dashboard: patient summary, timeline, risk trajectory, factor panel, data-quality panel, model card and export.",
            "Administration: dataset/model registration, offline drift report and model-promotion status.",
        ],
    )

    add_doc_heading(doc, "4.10 Technology Stack", 2)
    stack_rows = [
        ("Data/ML", "Python, pandas, scikit-learn, XGBoost, SHAP", "Mature tabular ML and explanation ecosystem"),
        ("API", "FastAPI + Pydantic", "Typed request/response contracts and automatic OpenAPI documentation"),
        ("Twin store", "PostgreSQL; JSONB for canonical event payloads", "Transactions, audit queries and reproducible state projection"),
        ("Frontend", "React + TypeScript + Plotly", "Component testing and interactive time-series/explanation views"),
        ("Experiment tracking", "MLflow or a lightweight local registry", "Model/data/code lineage and promotion state"),
        ("Deployment", "Docker Compose", "Repeatable local demonstration without cloud dependency"),
        ("Quality", "pytest, coverage, Ruff, mypy, Playwright", "Automated unit, type, API and UI checks"),
    ]
    table = doc.add_table(rows=1, cols=3)
    for idx, title in enumerate(("Layer", "Proposed technology", "Reason")):
        table.cell(0, idx).text = title
    for row_data in stack_rows:
        cells = table.add_row().cells
        for idx, value in enumerate(row_data):
            set_table_cell_text(cells[idx], value, size=9, bold=(idx == 0), color=TEAL if idx == 0 else INK)
    style_doc_table(table, widths=(1.25, 2.45, 3.3), font_size=9)
    add_table_caption(doc, "Table 9. Proposed implementation stack; substitutions may be documented.")

    add_doc_heading(doc, "4.11 Evaluation Plan", 2)
    eval_rows = [
        ("Discrimination", "AUROC and AUPRC with bootstrap 95% confidence intervals", "Report both; AUPRC is important under class imbalance"),
        ("Operating point", "Sensitivity, specificity, precision, recall and confusion matrix", "Threshold selected before final test evaluation"),
        ("Calibration", "Brier score, calibration curve and ECE", "Target ECE ≤ 0.08 is an engineering goal, not a clinical guarantee"),
        ("Baseline comparison", "Difference from prevalence-only and logistic-regression baselines", "Complex model must justify added complexity"),
        ("Subgroups", "Age band, menopausal status and tumour subtype where sample size permits", "Report gaps with uncertainty; do not conceal small groups"),
        ("Robustness", "Missing-modality ablation, range/error cases and seed sensitivity", "Prediction must include quality status"),
        ("System", "p50/p95 latency, state-rebuild determinism, concurrency and failure recovery", "p95 single-patient inference <2 s after warm-up"),
        ("Usability", "Task completion, critical error count and short usability questionnaire", "Five representative evaluators for prototype testing"),
    ]
    table = doc.add_table(rows=1, cols=3)
    for idx, title in enumerate(("Dimension", "Measure", "Decision rule / interpretation")):
        table.cell(0, idx).text = title
    for row_data in eval_rows:
        cells = table.add_row().cells
        for idx, value in enumerate(row_data):
            set_table_cell_text(cells[idx], value, size=8.6, bold=(idx == 0), color=TEAL if idx == 0 else INK)
    style_doc_table(table, widths=(1.35, 2.8, 2.85), font_size=8.6)
    add_table_caption(doc, "Table 10. Model and system evaluation plan.")

    add_doc_heading(doc, "4.12 Software Test Strategy", 2)
    tests = [
        ("Unit", "Validators, feature functions, state reducer, probability/calibration wrapper", "Boundary, missing, malformed and deterministic cases"),
        ("Contract", "FHIR-like adapter and prediction API schemas", "Known valid/invalid fixtures; backward-compatibility check"),
        ("Integration", "Event → state → snapshot → inference → audit record", "Golden synthetic patient trajectory"),
        ("Model", "No leakage, stable feature order, metric regression and explanation shape", "Pipeline invariants and frozen benchmark"),
        ("Security", "Authentication, authorization, secret scanning and safe logging", "Negative access tests; no identifiers in logs"),
        ("UI / end-to-end", "Timeline, risk view, warning states and export", "Playwright tests against deterministic demo data"),
        ("Recovery", "Invalid event, unavailable model and database restart", "Explicit error/status; no partial state commit"),
    ]
    table = doc.add_table(rows=1, cols=3)
    for idx, title in enumerate(("Level", "Scope", "Representative evidence")):
        table.cell(0, idx).text = title
    for row_data in tests:
        cells = table.add_row().cells
        for idx, value in enumerate(row_data):
            set_table_cell_text(cells[idx], value, size=8.8, bold=(idx == 0), color=TEAL if idx == 0 else INK)
    style_doc_table(table, widths=(1.15, 3.0, 2.85), font_size=8.8)
    add_table_caption(doc, "Table 11. Layered software test strategy.")

    add_doc_heading(doc, "4.13 Privacy, Ethics and Safety", 2)
    add_bullets(
        doc,
        [
            "Use only openly accessible, appropriately licensed retrospective datasets and synthetic demo records. Store no real names, addresses, contact details or hospital identifiers.",
            "Document dataset populations and known representation limitations. Evaluate subgroup metrics only when counts support a meaningful estimate.",
            "Show model version, intended use, excluded use, data limitations, calibration status and known failure modes in a model card.",
            "Label all predictions ‘Research prototype — not for diagnosis or treatment’. Do not generate drug or dosage recommendations.",
            "Treat SHAP and what-if outputs as model-behaviour explanations, not causal evidence. Immutable or sensitive attributes are not presented as change recommendations.",
            "Offline retraining requires a new model version, full validation and explicit promotion; drift alerts alone do not change production behaviour.",
        ],
    )

    add_doc_heading(doc, "4.14 Expected Outputs and Acceptance Evidence", 2)
    add_bullets(
        doc,
        [
            "Version-controlled source repository with setup, architecture, API and dataset documentation.",
            "Data dictionary, cohort-flow report and reproducible preprocessing pipeline.",
            "Baseline and calibrated candidate model with evaluation notebook/report and model card.",
            "Twin-state service, versioned prediction API, audit trail and synthetic FHIR demo fixtures.",
            "Responsive dashboard with timeline, risk trajectory, explanation and warning states.",
            "Automated test report, security checklist, deployment configuration and demonstration script.",
            "Final project report clearly separating observed results from expected/target results.",
        ],
    )

    add_doc_heading(doc, "4.15 Work Plan", 2)
    schedule = [
        ("1–2", "Requirements, literature, dataset access and endpoint/data dictionary", "Approved scope + source register"),
        ("3–4", "Cohort extraction, validation, de-identification and exploratory report", "Reproducible dataset build"),
        ("5–6", "Leakage-safe baseline and split/metric protocol", "Logistic baseline report"),
        ("7–8", "XGBoost, calibration, SHAP and robustness experiments", "Frozen candidate pipeline"),
        ("9–10", "Canonical event schema, twin state reducer and database", "State reconstruction tests"),
        ("11–12", "Prediction API, registry metadata and audit trail", "OpenAPI + integration tests"),
        ("13–14", "React dashboard, timeline and explanation/quality views", "Usable end-to-end prototype"),
        ("15–16", "Performance, security, subgroup and usability evaluation", "Evaluation evidence"),
        ("17", "Documentation, report, model card and deployment package", "Release candidate"),
        ("18", "Defence rehearsal, defect closure and final demonstration", "Final release"),
    ]
    table = doc.add_table(rows=1, cols=3)
    for idx, title in enumerate(("Weeks", "Activity", "Exit evidence")):
        table.cell(0, idx).text = title
    for row_data in schedule:
        cells = table.add_row().cells
        for idx, value in enumerate(row_data):
            set_table_cell_text(cells[idx], value, size=8.8, bold=(idx == 0), color=TEAL if idx == 0 else INK)
    style_doc_table(table, widths=(0.75, 4.35, 1.9), font_size=8.8)
    add_table_caption(doc, "Table 12. Indicative 18-week project schedule.")

    add_doc_heading(doc, "4.16 Risk Register", 2)
    risks = [
        ("R1", "Linked multimodal subset is too small", "High", "Make clinical–molecular model the MVP; treat imaging as optional late-fusion experiment."),
        ("R2", "Endpoint definitions differ across cohorts", "High", "Freeze a data dictionary; do not claim external validation when labels are not comparable."),
        ("R3", "Model is overfit or poorly calibrated", "High", "Restrict complexity, use patient-level splits, calibration and confidence intervals; report negative findings."),
        ("R4", "Dashboard implies clinical authority", "High", "Prominent intended-use banner, no prescriptions, model card and non-causal explanation language."),
        ("R5", "Synthetic longitudinal data is mistaken for efficacy evidence", "Medium", "Use it only for software/API testing; evaluate prediction metrics on retrospective real cohorts."),
        ("R6", "Team loses time to infrastructure", "Medium", "Docker Compose, minimal services, one database and staged ‘walking skeleton’ delivery."),
        ("R7", "Sensitive data enters repository or logs", "Low", "Open/synthetic sources only, automated secret scan and fixture review."),
    ]
    table = doc.add_table(rows=1, cols=4)
    for idx, title in enumerate(("ID", "Risk", "Impact", "Mitigation")):
        table.cell(0, idx).text = title
    for row_data in risks:
        cells = table.add_row().cells
        for idx, value in enumerate(row_data):
            set_table_cell_text(cells[idx], value, size=8.5, bold=(idx in (0, 2)), color=TEAL if idx == 0 else INK)
    style_doc_table(table, widths=(0.5, 2.2, 0.75, 3.55), font_size=8.5)
    add_table_caption(doc, "Table 13. Principal project risks and mitigations.")

    add_doc_heading(doc, "4.17 Expected Results and Limitations", 2)
    add_body_paragraph(
        doc,
        "At synopsis stage no performance result has been observed. The project expects to deliver a functioning, "
        "testable prototype and an honest comparison of two prespecified model families. An engineering target is AUROC "
        "of at least 0.75 with ECE at or below 0.08 on the held-out cohort, but failure to meet a target will be reported "
        "rather than hidden. The system result of greatest importance is a reproducible chain from event and provenance "
        "to twin state, calibrated prediction, explanation and audit record.",
    )
    add_body_paragraph(
        doc,
        "Limitations include retrospective cohort bias, incomplete temporal measurements, missing modalities, potential "
        "site/country shift, limited subgroup sample sizes and the non-causal nature of feature attribution. Synthetic "
        "FHIR records validate software behaviour, not clinical accuracy. Clinical deployment would require prospective "
        "multi-site validation, human-factors studies, privacy/security assessment, regulatory review and clinician governance.",
    )


REFERENCES = [
    "Asghar, U. S., & Chung, C. (2025). Application of digital twins for personalized oncology. Nature Reviews Cancer, 25, 823–825. https://doi.org/10.1038/s41568-025-00850-7",
    "Chen, T., & Guestrin, C. (2016). XGBoost: A scalable tree boosting system. Proceedings of the 22nd ACM SIGKDD International Conference on Knowledge Discovery and Data Mining, 785–794. https://doi.org/10.1145/2939672.2939785",
    "Clark, K., Vendt, B., Smith, K., et al. (2013). The Cancer Imaging Archive (TCIA): Maintaining and operating a public information repository. Journal of Digital Imaging, 26, 1045–1057. https://doi.org/10.1007/s10278-013-9622-7",
    "Collins, G. S., Moons, K. G. M., Dhiman, P., et al. (2024). TRIPOD+AI statement: Updated guidance for reporting clinical prediction models that use regression or machine learning methods. BMJ, 385, e078378. https://doi.org/10.1136/bmj-2023-078378",
    "Curtis, C., Shah, S. P., Chin, S.-F., et al. (2012). The genomic and transcriptomic architecture of 2,000 breast tumours reveals novel subgroups. Nature, 486, 346–352. https://doi.org/10.1038/nature10983",
    "Gama, J., Žliobaitė, I., Bifet, A., Pechenizkiy, M., & Bouchachia, A. (2014). A survey on concept drift adaptation. ACM Computing Surveys, 46(4), Article 44. https://doi.org/10.1145/2523813",
    "Guo, C., Pleiss, G., Sun, Y., & Weinberger, K. Q. (2017). On calibration of modern neural networks. Proceedings of the 34th International Conference on Machine Learning, 70, 1321–1330. https://proceedings.mlr.press/v70/guo17a.html",
    "Health Level Seven International. (2019). FHIR Release 4 (v4.0.1): Observation and DiagnosticReport resources. https://hl7.org/fhir/R4/",
    "International Medical Device Regulators Forum. (2025). Good machine learning practice for medical device development: Guiding principles. https://www.imdrf.org/",
    "Katsoulakis, E., Wang, Q., Wu, H., et al. (2024). Digital twins for health: A scoping review. npj Digital Medicine, 7, 77. https://doi.org/10.1038/s41746-024-01073-0",
    "Laubenbacher, R., Mehrad, B., Shmulevich, I., & Trayanova, N. (2024). Digital twins in medicine. Nature Computational Science, 4, 184–191. https://doi.org/10.1038/s43588-024-00607-6",
    "Lundberg, S. M., & Lee, S.-I. (2017). A unified approach to interpreting model predictions. Advances in Neural Information Processing Systems, 30. https://proceedings.neurips.cc/paper/7062-a-unified-approach-to-interpreting-model-predictions",
    "National Academies of Sciences, Engineering, and Medicine. (2024). Foundational research gaps and future directions for digital twins. The National Academies Press. https://doi.org/10.17226/26894",
    "National Cancer Institute. (n.d.). The Cancer Genome Atlas Program and Genomic Data Commons: TCGA-BRCA. Retrieved July 29, 2026, from https://www.cancer.gov/ccg/research/genome-sequencing/tcga",
    "The Cancer Genome Atlas Network. (2012). Comprehensive molecular portraits of human breast tumours. Nature, 490, 61–70. https://doi.org/10.1038/nature11412",
    "Venkatesh, K. P., Raza, M. M., & Kvedar, J. C. (2022). Health digital twins as tools for precision medicine: Considerations for computation, implementation, and regulation. npj Digital Medicine, 5, 150. https://doi.org/10.1038/s41746-022-00694-7",
    "Walonoski, J., Kramer, M., Nichols, J., et al. (2018). Synthea: An approach, method, and software mechanism for generating synthetic patients and the synthetic electronic health care record. Journal of the American Medical Informatics Association, 25(3), 230–238. https://doi.org/10.1093/jamia/ocx079",
]


def add_conclusion_and_references(doc: Document) -> None:
    add_doc_heading(doc, "5. CONCLUSION", 1, page_break=True)
    add_body_paragraph(
        doc,
        "This synopsis converts a broad and clinically over-ambitious idea into a feasible final-year software-engineering "
        "project. OncoTwin-BRCA will not claim to be a complete virtual patient or a treatment recommender. It will demonstrate "
        "the minimum defensible capabilities of a research digital twin: an individualized and versioned state, updates from "
        "new events, a predictive model, calibrated confidence, non-causal explanations, data-quality warnings, provenance, "
        "an audit trail and an interactive interface.",
    )
    add_body_paragraph(
        doc,
        "The expected contribution is a reproducible reference implementation that connects public breast-cancer evidence "
        "with sound software architecture and transparent evaluation. Its success will be judged by the integrity of the "
        "data-to-decision chain and the honesty of the reported limitations, not by an unsupported clinical claim. A future "
        "phase could add prospectively collected longitudinal data, clinician-led usability studies and causal simulation, "
        "but only under appropriate ethics, governance and validation.",
    )

    add_doc_heading(doc, "6. REFERENCES", 1, page_break=True)
    for index, reference in enumerate(REFERENCES, 1):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        p.paragraph_format.left_indent = Inches(0.32)
        p.paragraph_format.first_line_indent = Inches(-0.32)
        p.paragraph_format.space_after = Pt(5)
        p.paragraph_format.line_spacing = 1.15
        r = p.add_run(f"{index}. {reference}")
        set_run_font(r, size=10.5)


def build_docx(logos: tuple[io.BytesIO | None, io.BytesIO | None]) -> None:
    doc = Document()
    set_doc_styles(doc)
    core = doc.core_properties
    core.title = PROJECT_TITLE
    core.subject = "B.Tech CSE (AI) Project Synopsis, Session 2026–27"
    core.author = "Student team — editable placeholders"
    core.keywords = "digital twin, breast cancer, explainable AI, FHIR, software engineering"
    core.comments = "Research-only project synopsis generated from authoritative sources."

    add_cover_page(doc, logos)
    add_abstract_and_front_matter(doc)
    add_introduction(doc)
    add_literature_review(doc)
    add_problem_and_objectives(doc)
    add_methodology(doc)
    add_conclusion_and_references(doc)
    OUT.mkdir(parents=True, exist_ok=True)
    doc.save(DOCX_PATH)


# --- PowerPoint helpers ----------------------------------------------------


def ppt_set_run(run, *, size=16, bold=False, color=INK, font="Arial", italic=False) -> None:
    run.font.name = font
    run.font.size = PPt(size)
    run.font.bold = bold
    run.font.italic = italic
    run.font.color.rgb = ppt_rgb(color)


def ppt_clear_body_placeholders(slide) -> None:
    title_shape = slide.shapes.title
    for shape in slide.shapes:
        if not getattr(shape, "is_placeholder", False):
            continue
        if title_shape is not None and shape == title_shape:
            continue
        text = getattr(shape, "text", "").strip()
        if text.isdigit():
            continue
        if getattr(shape, "has_text_frame", False):
            shape.text_frame.clear()


def ppt_set_title(slide, title: str) -> None:
    shape = slide.shapes.title
    if shape is None:
        shape = slide.shapes.add_textbox(PInches(0.6), PInches(0.4), PInches(8.8), PInches(0.55))
    shape.text = title
    tf = shape.text_frame
    tf.clear()
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    p.space_after = PPt(0)
    r = p.add_run()
    r.text = title
    ppt_set_run(r, size=21, bold=True, color=NAVY, font="Times New Roman")


def ppt_set_slide_number(slide, number: int) -> None:
    for shape in slide.shapes:
        if getattr(shape, "is_placeholder", False) and getattr(shape, "has_text_frame", False):
            text = shape.text.strip()
            if text.isdigit() or "‹#›" in text:
                shape.text = str(number)
                for p in shape.text_frame.paragraphs:
                    for r in p.runs:
                        ppt_set_run(r, size=8, color=MUTED)


def ppt_add_text(
    slide,
    x,
    y,
    w,
    h,
    text,
    *,
    size=15,
    bold=False,
    color=INK,
    font="Arial",
    align=PP_ALIGN.LEFT,
    valign=MSO_ANCHOR.TOP,
    margin=0.06,
    fill=None,
    line=None,
    radius=False,
    italic=False,
    line_spacing=1.05,
):
    if fill is not None or line is not None:
        shape_type = MSO_AUTO_SHAPE_TYPE.ROUNDED_RECTANGLE if radius else MSO_AUTO_SHAPE_TYPE.RECTANGLE
        shape = slide.shapes.add_shape(shape_type, PInches(x), PInches(y), PInches(w), PInches(h))
        shape.fill.solid()
        shape.fill.fore_color.rgb = ppt_rgb(fill or WHITE)
        if line:
            shape.line.color.rgb = ppt_rgb(line)
            shape.line.width = PPt(1.2)
        else:
            shape.line.fill.background()
    else:
        shape = slide.shapes.add_textbox(PInches(x), PInches(y), PInches(w), PInches(h))
    tf = shape.text_frame
    tf.clear()
    tf.word_wrap = True
    tf.margin_left = PInches(margin)
    tf.margin_right = PInches(margin)
    tf.margin_top = PInches(margin)
    tf.margin_bottom = PInches(margin)
    tf.vertical_anchor = valign
    p = tf.paragraphs[0]
    p.alignment = align
    p.space_after = PPt(0)
    p.line_spacing = line_spacing
    r = p.add_run()
    r.text = text
    ppt_set_run(r, size=size, bold=bold, color=color, font=font, italic=italic)
    return shape


def ppt_add_rich_text(
    slide,
    x,
    y,
    w,
    h,
    paragraphs: Sequence[tuple[str, bool, str]],
    *,
    size=14,
    fill=None,
    line=None,
    radius=False,
    bullet=False,
    gap=4,
    margin=0.1,
):
    shape_type = MSO_AUTO_SHAPE_TYPE.ROUNDED_RECTANGLE if radius else MSO_AUTO_SHAPE_TYPE.RECTANGLE
    if fill is not None or line is not None:
        shape = slide.shapes.add_shape(shape_type, PInches(x), PInches(y), PInches(w), PInches(h))
        shape.fill.solid()
        shape.fill.fore_color.rgb = ppt_rgb(fill or WHITE)
        if line:
            shape.line.color.rgb = ppt_rgb(line)
            shape.line.width = PPt(1.0)
        else:
            shape.line.fill.background()
    else:
        shape = slide.shapes.add_textbox(PInches(x), PInches(y), PInches(w), PInches(h))
    tf = shape.text_frame
    tf.clear()
    tf.word_wrap = True
    tf.margin_left = PInches(margin)
    tf.margin_right = PInches(margin)
    tf.margin_top = PInches(margin)
    tf.margin_bottom = PInches(margin)
    for idx, (text, bold, color) in enumerate(paragraphs):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.space_after = PPt(gap)
        p.line_spacing = 1.0
        p.level = 0
        if bullet:
            p.text = "• "
            p.runs[0].font.color.rgb = ppt_rgb(TEAL)
        r = p.add_run()
        r.text = text
        ppt_set_run(r, size=size, bold=bold, color=color)
    return shape


def ppt_add_card(
    slide,
    x,
    y,
    w,
    h,
    heading,
    body,
    *,
    fill=LIGHT_TEAL,
    line=TEAL,
    heading_color=TEAL,
    body_size=13,
    heading_size=15,
):
    shape = slide.shapes.add_shape(
        MSO_AUTO_SHAPE_TYPE.ROUNDED_RECTANGLE, PInches(x), PInches(y), PInches(w), PInches(h)
    )
    shape.fill.solid()
    shape.fill.fore_color.rgb = ppt_rgb(fill)
    shape.line.color.rgb = ppt_rgb(line)
    shape.line.width = PPt(1.2)
    tf = shape.text_frame
    tf.clear()
    tf.word_wrap = True
    tf.margin_left = PInches(0.12)
    tf.margin_right = PInches(0.12)
    tf.margin_top = PInches(0.10)
    tf.margin_bottom = PInches(0.08)
    p = tf.paragraphs[0]
    p.space_after = PPt(4)
    r = p.add_run()
    r.text = heading
    ppt_set_run(r, size=heading_size, bold=True, color=heading_color)
    p2 = tf.add_paragraph()
    p2.space_after = PPt(0)
    p2.line_spacing = 0.98
    r2 = p2.add_run()
    r2.text = body
    ppt_set_run(r2, size=body_size, color=INK)
    return shape


def ppt_add_chevron(slide, x, y, w, h, color=NAVY):
    shape = slide.shapes.add_shape(
        MSO_AUTO_SHAPE_TYPE.CHEVRON, PInches(x), PInches(y), PInches(w), PInches(h)
    )
    shape.fill.solid()
    shape.fill.fore_color.rgb = ppt_rgb(color)
    shape.line.fill.background()
    return shape


def ppt_add_table(
    slide,
    x,
    y,
    w,
    h,
    data: Sequence[Sequence[str]],
    *,
    col_widths: Sequence[float] | None = None,
    font_size=11.5,
    header_size=11.5,
    first_col_bold=True,
    alignments: Sequence[PP_ALIGN] | None = None,
):
    rows = len(data)
    cols = len(data[0])
    table_shape = slide.shapes.add_table(rows, cols, PInches(x), PInches(y), PInches(w), PInches(h))
    table = table_shape.table
    if col_widths:
        total = sum(col_widths)
        for idx, cw in enumerate(col_widths):
            table.columns[idx].width = PInches(w * cw / total)
    for r_idx, row in enumerate(data):
        for c_idx, value in enumerate(row):
            cell = table.cell(r_idx, c_idx)
            cell.text = ""
            cell.margin_left = PInches(0.06)
            cell.margin_right = PInches(0.06)
            cell.margin_top = PInches(0.03)
            cell.margin_bottom = PInches(0.03)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.fill.solid()
            if r_idx == 0:
                cell.fill.fore_color.rgb = ppt_rgb(NAVY)
            else:
                cell.fill.fore_color.rgb = ppt_rgb(WHITE if r_idx % 2 else LIGHT_GRAY)
            p = cell.text_frame.paragraphs[0]
            p.alignment = alignments[c_idx] if alignments else PP_ALIGN.LEFT
            p.space_after = PPt(0)
            p.line_spacing = 0.95
            rr = p.add_run()
            rr.text = value
            ppt_set_run(
                rr,
                size=header_size if r_idx == 0 else font_size,
                bold=(r_idx == 0 or (first_col_bold and c_idx == 0)),
                color=WHITE if r_idx == 0 else (TEAL if c_idx == 0 else INK),
            )
    return table_shape


def ppt_set_notes(slide, text: str) -> None:
    try:
        notes_tf = slide.notes_slide.notes_text_frame
        notes_tf.text = text
    except Exception:
        # Notes support differs across python-pptx releases; the deck remains valid without them.
        pass


def ppt_style_cover(prs: Presentation) -> None:
    slide = prs.slides[0]
    for shape in slide.shapes:
        name = shape.name
        if name == "Text Box 4":
            shape.height = PInches(0.86)
            shape.text = (
                f"Project ID: {PROJECT_ID}\n"
                "“OncoTwin-BRCA: Explainable Digital Twin for\n"
                "Longitudinal Breast-Cancer Recurrence-Risk Monitoring”"
            )
            for p_idx, p in enumerate(shape.text_frame.paragraphs):
                p.alignment = PP_ALIGN.CENTER
                for r in p.runs:
                    ppt_set_run(
                        r,
                        size=10.5 if p_idx == 0 else 13.2,
                        bold=True,
                        color=TEAL if p_idx == 0 else NAVY,
                        font="Times New Roman",
                    )
        elif name == "Rectangle 6":
            shape.text = "PRESENTED BY:\n" + "\n".join(
                f"{idx}. {student} — {roll}" for idx, (student, roll) in enumerate(STUDENTS, 1)
            )
            for p_idx, p in enumerate(shape.text_frame.paragraphs):
                for r in p.runs:
                    ppt_set_run(r, size=9.5, bold=(p_idx == 0), color=INK)
        elif name == "Rectangle 2":
            shape.text = (
                "SUPERVISED BY:\n"
                f"{SUPERVISOR}\n{SUPERVISOR_DESIGNATION}\nDepartment of CSE (AI)"
            )
            for p_idx, p in enumerate(shape.text_frame.paragraphs):
                for r in p.runs:
                    ppt_set_run(r, size=9.5, bold=(p_idx == 0), color=INK)
        elif name == "TextBox 5":
            shape.text = "Department of Computer Science & Engineering (AI)"
            for p in shape.text_frame.paragraphs:
                p.alignment = PP_ALIGN.CENTER
                for r in p.runs:
                    ppt_set_run(r, size=13.5, bold=True, color=NAVY, font="Times New Roman")
        elif name == "TextBox 3":
            shape.text = (
                "ABES Institute of Technology, Ghaziabad\n"
                "Affiliated to Dr. A.P.J. Abdul Kalam Technical University\n"
                "Session 2026–27"
            )
            for p in shape.text_frame.paragraphs:
                p.alignment = PP_ALIGN.CENTER
                for r in p.runs:
                    ppt_set_run(r, size=9.5, bold=True, color=INK)
    ppt_set_notes(
        slide,
        "Introduce the title and state the scope in one sentence: a research-only breast-cancer recurrence-risk "
        "digital twin. Replace every bracketed identity field before submission.",
    )


def build_pptx() -> tuple[io.BytesIO | None, io.BytesIO | None]:
    if not PPT_TEMPLATE.exists():
        raise FileNotFoundError(PPT_TEMPLATE)
    prs = Presentation(PPT_TEMPLATE)
    logos = get_template_logos(prs)
    ppt_style_cover(prs)

    # Repurpose the supplied template slides and add one final slide.
    for slide_index in range(1, len(prs.slides)):
        ppt_clear_body_placeholders(prs.slides[slide_index])

    # Slide 2 — contents
    s = prs.slides[1]
    ppt_set_title(s, "Table of Contents")
    entries = [
        ("01", "Abstract"),
        ("02", "Introduction"),
        ("03", "Objectives"),
        ("04", "Literature Survey"),
        ("05", "Problem / Gap"),
        ("06", "Research Gap"),
        ("07", "Proposed Methodology"),
        ("08", "Conclusion & References"),
    ]
    for idx, (num, label) in enumerate(entries):
        col = idx % 2
        row = idx // 2
        x = 1.0 + col * 4.35
        y = 1.28 + row * 0.82
        ppt_add_text(s, x, y, 0.55, 0.48, num, size=13, bold=True, color=WHITE, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE, fill=TEAL, line=TEAL, radius=True)
        ppt_add_text(s, x + 0.68, y, 3.15, 0.48, label, size=15, bold=True, color=INK, valign=MSO_ANCHOR.MIDDLE)
    ppt_add_text(
        s,
        1.0,
        4.65,
        8.0,
        0.35,
        "Narrative: need → evidence → gap → feasible engineering solution",
        size=11.5,
        italic=True,
        color=MUTED,
        align=PP_ALIGN.CENTER,
    )
    ppt_set_notes(s, "Preview the structure. The deck follows the college's required order.")

    # Slide 3 — abstract
    s = prs.slides[2]
    ppt_set_title(s, "Abstract")
    ppt_add_text(
        s,
        0.85,
        1.18,
        8.3,
        0.63,
        "A research-only, stateful digital twin that converts dated breast-cancer observations into a traceable, "
        "calibrated recurrence-risk trajectory.",
        size=16,
        bold=True,
        color=NAVY,
        align=PP_ALIGN.CENTER,
        valign=MSO_ANCHOR.MIDDLE,
        fill=LIGHT_GOLD,
        line=GOLD,
        radius=True,
    )
    ppt_add_card(s, 0.85, 2.02, 2.55, 2.05, "NEED", "Static cancer-AI demos lose the patient timeline, often hide uncertainty and may overstate clinical use.", fill=LIGHT_RED, line=RED, heading_color=RED, body_size=13.2)
    ppt_add_card(s, 3.72, 2.02, 2.55, 2.05, "BUILD", "Event-sourced twin state + FHIR-like updates + calibrated XGBoost + SHAP + audit-ready dashboard.", fill=LIGHT_TEAL, line=TEAL, heading_color=TEAL, body_size=13.2)
    ppt_add_card(s, 6.59, 2.02, 2.55, 2.05, "EVALUATE", "Patient-level splits; AUROC/AUPRC, calibration, subgroup checks, latency, security and automated tests.", fill=LIGHT_BLUE, line=BLUE, heading_color=BLUE, body_size=13.2)
    ppt_add_text(s, 0.95, 4.45, 8.1, 0.42, "Output: an implementable software prototype—not a diagnosis or treatment recommender.", size=12.5, bold=True, color=TEAL, align=PP_ALIGN.CENTER)
    ppt_add_text(s, 7.05, 4.92, 2.05, 0.18, "Sources: NASEM (2024); Katsoulakis et al. (2024)", size=8.3, color=MUTED, align=PP_ALIGN.RIGHT)
    ppt_set_notes(s, "Explain the one-sentence contribution. Stress that all results are expected targets at synopsis stage.")

    # Slide 4 — introduction
    s = prs.slides[3]
    ppt_set_title(s, "Introduction")
    ppt_add_card(
        s,
        0.72,
        1.23,
        3.35,
        2.55,
        "What is a useful patient digital twin?",
        "An individualized virtual state connected to dated patient data, able to update, predict and preserve provenance—not just a 3D model or one-time classifier.",
        fill=LIGHT_BLUE,
        line=BLUE,
        heading_color=BLUE,
        body_size=14,
        heading_size=15.5,
    )
    loop_y = 1.28
    ppt_add_card(s, 4.42, loop_y, 1.25, 1.0, "PATIENT", "New observation", fill=LIGHT_TEAL, line=TEAL, heading_color=TEAL, body_size=11.2, heading_size=12.5)
    ppt_add_chevron(s, 5.72, loop_y + 0.35, 0.30, 0.28, TEAL)
    ppt_add_card(s, 6.10, loop_y, 1.36, 1.0, "TWIN STATE", "Versioned update", fill=LIGHT_GOLD, line=GOLD, heading_color=GOLD, body_size=11.2, heading_size=12.5)
    ppt_add_chevron(s, 7.51, loop_y + 0.35, 0.30, 0.28, GOLD)
    ppt_add_card(s, 7.89, loop_y, 1.40, 1.0, "OUTPUT", "Risk + XAI", fill="E9F4EC", line=GREEN, heading_color=GREEN, body_size=11.2, heading_size=12.5)
    ppt_add_text(
        s,
        4.52,
        2.62,
        4.79,
        1.16,
        "Chosen use case\nFive-year recurrence-risk monitoring after breast-cancer diagnosis",
        size=15,
        bold=True,
        color=NAVY,
        align=PP_ALIGN.CENTER,
        valign=MSO_ANCHOR.MIDDLE,
        fill=LIGHT_GOLD,
        line=GOLD,
        radius=True,
    )
    ppt_add_text(s, 0.82, 4.20, 8.35, 0.6, "Scope boundary: clinical + selected molecular variables; synthetic FHIR for longitudinal software testing; optional imaging-derived features only if the linked subset is adequate.", size=12.2, color=INK, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE, fill=LIGHT_GRAY, line=MID_GRAY, radius=True)
    ppt_add_text(s, 6.7, 4.94, 2.4, 0.18, "Venkatesh et al. (2022); NASEM (2024)", size=8.3, color=MUTED, align=PP_ALIGN.RIGHT)
    ppt_set_notes(s, "Contrast a static prediction row with a state that is reconstructed from events. Explain why recurrence monitoring is feasible and defensible.")

    # Slide 5 — objectives
    s = prs.slides[4]
    ppt_set_title(s, "Objectives")
    objectives = [
        ("O1  DATA CONTRACT", "Canonical schema + adapters for cohort and FHIR-like events", LIGHT_BLUE, BLUE),
        ("O2  TWIN STATE", "Immutable events + deterministic, versioned state", LIGHT_TEAL, TEAL),
        ("O3  RISK MODEL", "Logistic baseline vs calibrated XGBoost", LIGHT_GOLD, GOLD),
        ("O4  TRUST LAYER", "SHAP, calibration, missingness and quality flags", "E9F4EC", GREEN),
        ("O5  APPLICATION", "Typed API + dashboard + audit-ready export", "EEF1F3", NAVY),
        ("O6  EVIDENCE", "Model, subgroup, latency, security and test report", LIGHT_RED, RED),
    ]
    for idx, (heading, body, fill, line) in enumerate(objectives):
        col = idx % 3
        row = idx // 3
        ppt_add_card(s, 0.62 + col * 3.08, 1.25 + row * 1.48, 2.72, 1.18, heading, body, fill=fill, line=line, heading_color=line, body_size=12.2, heading_size=13.3)
    ppt_add_text(s, 0.8, 4.45, 8.4, 0.53, "Non-goal: no autonomous diagnosis, causal treatment effect, drug/dose recommendation or real-hospital deployment.", size=12.5, bold=True, color=RED, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE, fill=LIGHT_RED, line=RED, radius=True)
    ppt_set_notes(s, "Each objective has a tangible artefact or acceptance test. Point out the explicit non-goal.")

    # Slide 6 — literature survey
    s = prs.slides[5]
    ppt_set_title(s, "Literature Survey")
    lit_data = [
        ["Source", "What it establishes", "What remains open"],
        ["Venkatesh et al. (2022)", "Multimodal, updated health twins", "Implementation + governance"],
        ["Katsoulakis et al. (2024)", "Physical–virtual–connection; 5Is", "Field still early / heterogeneous"],
        ["Laubenbacher et al. (2024)", "Oncology is a leading DT area", "Integration + privacy barriers"],
        ["TCGA / METABRIC (2012)", "Clinical–molecular heterogeneity", "Static retrospective cohorts"],
        ["Lundberg & Lee (2017)", "SHAP feature attribution", "Not causal; needs safe framing"],
        ["Collins et al. (2024)", "TRIPOD+AI transparency", "Reporting guide, not architecture"],
    ]
    ppt_add_table(s, 0.62, 1.18, 8.76, 3.2, lit_data, col_widths=[1.9, 3.2, 3.3], font_size=10.4, header_size=10.8)
    ppt_add_text(
        s,
        0.76,
        4.53,
        8.48,
        0.48,
        "Synthesis: the components exist; the missing student-scale contribution is an integrated, auditable and safely scoped implementation.",
        size=12.1,
        bold=True,
        color=NAVY,
        align=PP_ALIGN.CENTER,
        valign=MSO_ANCHOR.MIDDLE,
        fill=LIGHT_GOLD,
        line=GOLD,
        radius=True,
    )
    ppt_set_notes(s, "Do not read every row. Explain the synthesis: this project contributes disciplined integration, not a new clinical discovery.")

    # Slide 7 — problem statement
    s = prs.slides[6]
    ppt_set_title(s, "Problem Statement / Gap Identification")
    gaps = [
        ("STATIC SNAPSHOT", "Timeline and state history lost"),
        ("UNCALIBRATED SCORE", "Probability may not mean observed risk"),
        ("OPAQUE OUTPUT", "No inspectable factor trail"),
        ("NO PROVENANCE", "Data/model version not traceable"),
    ]
    for idx, (heading, body) in enumerate(gaps):
        ppt_add_card(s, 0.67, 1.22 + idx * 0.82, 3.05, 0.66, heading, body, fill=LIGHT_RED, line=RED, heading_color=RED, body_size=10.8, heading_size=12.2)
    ppt_add_text(
        s,
        4.12,
        1.22,
        5.17,
        2.42,
        "How can a final-year software prototype maintain a traceable, continuously updated virtual state for a breast-cancer patient and produce explainable, calibrated recurrence-risk estimates from heterogeneous public and synthetic data—without presenting them as clinical advice?",
        size=16,
        bold=True,
        color=NAVY,
        align=PP_ALIGN.CENTER,
        valign=MSO_ANCHOR.MIDDLE,
        fill=LIGHT_GOLD,
        line=GOLD,
        radius=True,
        margin=0.18,
    )
    ppt_add_text(s, 4.12, 3.88, 5.17, 0.82, "Engineering constraint\nNew patient events update the twin immediately; model retraining remains offline and gated by validation.", size=12.5, bold=True, color=TEAL, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE, fill=LIGHT_TEAL, line=TEAL, radius=True)
    ppt_set_notes(s, "State the problem exactly. Emphasize the distinction between continuous patient updates and controlled model updates.")

    # Slide 8 — research gap
    s = prs.slides[7]
    ppt_set_title(s, "Research Gap")
    matrix = [
        ["Capability", "Static AI demo", "DT literature", "Proposed"],
        ["Versioned state", "No", "Partial", "Yes"],
        ["Event update path", "No", "Conceptual", "Yes"],
        ["Calibrated risk", "Rare", "Recommended", "Required"],
        ["XAI + limits", "Optional", "Recommended", "Required"],
        ["Audit + model version", "Rare", "Recommended", "Required"],
        ["FHIR-like demo", "Rare", "Recommended", "Yes"],
        ["Treatment prescription", "Overclaimed", "Future aim", "Excluded"],
    ]
    ppt_add_table(
        s,
        0.72,
        1.18,
        8.56,
        3.67,
        matrix,
        col_widths=[2.3, 1.75, 1.9, 1.75],
        font_size=10.5,
        header_size=10.5,
        alignments=[PP_ALIGN.LEFT, PP_ALIGN.CENTER, PP_ALIGN.CENTER, PP_ALIGN.CENTER],
    )
    ppt_add_text(s, 0.95, 4.95, 8.1, 0.18, "Novelty = safe, standards-aware integration and traceability—not autonomous clinical intelligence.", size=10.2, bold=True, color=TEAL, align=PP_ALIGN.CENTER)
    ppt_set_notes(s, "Use the last row to demonstrate responsible scope. The prototype deliberately excludes the riskiest unsupported claim.")

    # Slide 9 — methodology
    s = prs.slides[8]
    ppt_set_title(s, "Proposed Methodology (Solution)")
    stages = [
        ("1  DATA", "METABRIC / TCGA\nSynthea FHIR\noptional TCIA features", LIGHT_BLUE, BLUE),
        ("2  INGEST", "validate • map\nquality • provenance", LIGHT_TEAL, TEAL),
        ("3  TWIN", "events • state\nsnapshot • audit", LIGHT_GOLD, GOLD),
        ("4  MODEL", "logistic vs XGBoost\ncalibrate • SHAP", "EEF1F3", NAVY),
        ("5  UI", "timeline • risk\nfactors • warnings", "E9F4EC", GREEN),
    ]
    for idx, (heading, body, fill, line) in enumerate(stages):
        x = 0.45 + idx * 1.87
        ppt_add_card(s, x, 1.35, 1.57, 1.55, heading, body, fill=fill, line=line, heading_color=line, body_size=10.9, heading_size=12.2)
        if idx < len(stages) - 1:
            ppt_add_chevron(s, x + 1.59, 1.96, 0.24, 0.26, NAVY)
    ppt_add_text(s, 0.62, 3.18, 2.05, 1.2, "EVALUATE MODEL\nAUROC • AUPRC\nBrier • ECE\nsubgroup + ablation", size=11.5, bold=True, color=BLUE, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE, fill=LIGHT_BLUE, line=BLUE, radius=True)
    ppt_add_text(s, 2.91, 3.18, 2.05, 1.2, "TEST SYSTEM\nunit • contract\nintegration • UI\nsecurity • recovery", size=11.5, bold=True, color=TEAL, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE, fill=LIGHT_TEAL, line=TEAL, radius=True)
    ppt_add_text(s, 5.20, 3.18, 2.05, 1.2, "GOVERN\nmodel/data version\nintended use\npromotion gate", size=11.5, bold=True, color=GOLD, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE, fill=LIGHT_GOLD, line=GOLD, radius=True)
    ppt_add_text(s, 7.49, 3.18, 1.89, 1.2, "ACCEPT\np95 < 2 s\ncore tests ≥80%\nquality status always", size=11.2, bold=True, color=GREEN, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE, fill="E9F4EC", line=GREEN, radius=True)
    ppt_add_text(s, 0.73, 4.64, 8.55, 0.44, "Critical control: patient state updates continuously; a population model changes only through offline evaluation and an explicit release.", size=11.5, bold=True, color=RED, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE, fill=LIGHT_RED, line=RED, radius=True)
    ppt_set_notes(s, "Walk left to right, then use the bottom row to show this is a software-engineering project. Explain the validation gate.")

    # Slide 10 — conclusion
    s = prs.slides[9]
    ppt_set_title(s, "Conclusion")
    ppt_add_card(s, 0.72, 1.25, 2.65, 2.7, "WHAT WILL BE DELIVERED", "A reproducible data pipeline, stateful twin service, calibrated model, explanations, typed API, dashboard, audit trail and test evidence.", fill=LIGHT_TEAL, line=TEAL, heading_color=TEAL, body_size=13.3, heading_size=14.5)
    ppt_add_card(s, 3.68, 1.25, 2.65, 2.7, "WHY IT IS FEASIBLE", "One cancer, one endpoint, tabular baseline-first modelling, public/synthetic data, optional imaging and a minimal deployable architecture.", fill=LIGHT_GOLD, line=GOLD, heading_color=GOLD, body_size=13.3, heading_size=14.5)
    ppt_add_card(s, 6.64, 1.25, 2.65, 2.7, "WHAT IT WILL NOT CLAIM", "No medical-device status, treatment prescription, causal effect, prospective validation or real-hospital readiness.", fill=LIGHT_RED, line=RED, heading_color=RED, body_size=13.3, heading_size=14.5)
    ppt_add_text(s, 0.85, 4.30, 8.3, 0.64, "Expected contribution: a transparent and auditable minimum viable patient digital twin for longitudinal cancer-risk research.", size=14.2, bold=True, color=NAVY, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE, fill=LIGHT_BLUE, line=BLUE, radius=True)
    ppt_set_notes(s, "At synopsis stage, say ‘will’ and ‘expected’ rather than presenting model metrics as completed results.")

    # Slide 11 — references
    s = prs.slides[10]
    ppt_set_title(s, "References")
    if s.shapes.title is not None:
        s.shapes.title.top = PInches(0.28)
        s.shapes.title.height = PInches(0.50)
    left_refs = [
        "1. NASEM. (2024). Foundational Research Gaps and Future Directions for Digital Twins. doi:10.17226/26894",
        "2. Venkatesh, K. P., et al. (2022). Health digital twins as tools for precision medicine. npj Digital Medicine, 5, 150.",
        "3. Katsoulakis, E., et al. (2024). Digital twins for health: A scoping review. npj Digital Medicine, 7, 77.",
        "4. Laubenbacher, R., et al. (2024). Digital twins in medicine. Nature Computational Science, 4, 184–191.",
        "5. Asghar, U. S., & Chung, C. (2025). Application of digital twins for personalized oncology. Nature Reviews Cancer, 25.",
        "6. TCGA Network. (2012). Comprehensive molecular portraits of human breast tumours. Nature, 490, 61–70.",
    ]
    right_refs = [
        "7. Curtis, C., et al. (2012). Genomic and transcriptomic architecture of 2,000 breast tumours. Nature, 486, 346–352.",
        "8. Lundberg, S. M., & Lee, S.-I. (2017). A unified approach to interpreting model predictions. NeurIPS 30.",
        "9. Guo, C., et al. (2017). On calibration of modern neural networks. ICML, 1321–1330.",
        "10. Collins, G. S., et al. (2024). TRIPOD+AI statement. BMJ, 385, e078378.",
        "11. HL7 International. (2019). FHIR Release 4 (v4.0.1). https://hl7.org/fhir/R4/",
        "12. Walonoski, J., et al. (2018). Synthea. JAMIA, 25(3), 230–238.",
    ]
    ppt_add_rich_text(s, 0.68, 1.38, 4.18, 3.66, [(t, False, INK) for t in left_refs], size=9.5, fill=LIGHT_GRAY, line=MID_GRAY, radius=True, gap=5, margin=0.13)
    ppt_add_rich_text(s, 5.13, 1.38, 4.18, 3.66, [(t, False, INK) for t in right_refs], size=9.5, fill=LIGHT_GRAY, line=MID_GRAY, radius=True, gap=5, margin=0.13)
    ppt_set_notes(s, "The full APA reference list is in the synopsis. These are the key defence references.")

    # Add slide 12.
    s = prs.slides.add_slide(prs.slide_layouts[2])
    ppt_clear_body_placeholders(s)
    ppt_set_title(s, "Thank You")
    ppt_add_text(s, 1.0, 1.5, 8.0, 0.9, SHORT_TITLE, size=27, bold=True, color=NAVY, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)
    ppt_add_text(s, 1.1, 2.42, 7.8, 0.92, "Explainable • Stateful • Calibrated • Auditable", size=17, bold=True, color=TEAL, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE, fill=LIGHT_TEAL, line=TEAL, radius=True)
    ppt_add_text(s, 1.0, 3.65, 8.0, 0.4, "Questions?", size=22, bold=True, color=NAVY, align=PP_ALIGN.CENTER)
    ppt_add_text(s, 1.0, 4.28, 8.0, 0.38, "Research prototype — not for diagnosis or treatment", size=12.5, bold=True, color=RED, align=PP_ALIGN.CENTER)
    ppt_set_notes(s, "Invite questions. Keep the research-only boundary visible during the discussion.")

    for idx, slide in enumerate(prs.slides, 1):
        ppt_set_slide_number(slide, idx)
    prs.core_properties.title = PROJECT_TITLE
    prs.core_properties.subject = "B.Tech CSE (AI) Project Presentation, Session 2026–27"
    prs.core_properties.author = "Student team — editable placeholders"
    prs.core_properties.keywords = "digital twin, breast cancer, explainable AI, FHIR, software engineering"
    OUT.mkdir(parents=True, exist_ok=True)
    prs.save(PPTX_PATH)
    return logos


def write_handoff() -> None:
    text = f"""ONCOTWIN-BRCA DELIVERABLES
===========================

Files
-----
1. {DOCX_PATH.name}
2. {PPTX_PATH.name}

Required edits before submission
--------------------------------
- Replace {PROJECT_ID}.
- Replace all four [Student Name] and [Roll No.] placeholders.
- Replace {SUPERVISOR} and {SUPERVISOR_DESIGNATION}.
- If you edit the synopsis, update the Table of Contents page numbers in Word.
- Keep statements about model performance in future/expected form until experiments are completed.

Scope used
----------
Research-only five-year breast-cancer recurrence-risk monitoring.
No diagnosis, treatment prescription, drug/dose recommendation, causal treatment effect,
real-hospital deployment or medical-device claim.

The supplied college PowerPoint template is preserved as the base design. The synopsis uses
Times New Roman 12 pt body text, 16/14 pt headings and 1.5 line spacing as required.
"""
    HANDOFF_PATH.write_text(text, encoding="utf-8")


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    logos = build_pptx()
    build_docx(logos)
    write_handoff()
    print(DOCX_PATH)
    print(PPTX_PATH)
    print(HANDOFF_PATH)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
