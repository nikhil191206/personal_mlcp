"""The Version 2 report: one page in the Atlas Copco format (new_format_MSA_V2.png), and the Word research brief.

Owner: Sachi (sachi.md Tasks 2 and 6). Engine contract (00_PARENT.md 4.3):

    build(job) -> Report(values{field_id: text}, logo_path?, product_image_path?, versions[])
    export(job, fmt) -> bytes        fmt: "pptx", "pdf" (the one-page report) or "docx" (the research brief)

build() fills every field of atlas.v2.fields:
    personal fields (ceo, contact)  always "to complete" until Atlas Copco confirms (parent rule 3)
    assessment and value blocks     the draft answers in job.assessment
    all other fields                the reviewed data points: rejected citations and blocked sites never count;
                                    when sources disagree (conflict) both values are shown, marked
    anything else                   "to complete" (parent rule 2)

The page: company name, company logo, six blocks with the template's labels and attachment hints, the product
picture, the TRL scale with the assessed level marked, the version table and the Atlas Copco Group logo.
Long values are shortened (word boundary, "…") until every block fits its box, so the page never overflows.
Every filled value carries a "source" link to its data point's page.

The page layout and colours follow Version 1's company sheet (atlas/report/company_sheet.py).
"""
from __future__ import annotations

import math
from datetime import date
from io import BytesIO
from pathlib import Path
from typing import Optional

from atlas.report.build import truncate
from atlas.v2 import fields as F
from atlas.v2.review import _agree, _get, normalise_value, unused_reasons

ROOT = Path(__file__).resolve().parents[2]
GROUP_LOGO = ROOT / "Final_UI" / "public" / "atlas-copco-group-logo.png"
LOGO_BLUE = (0x00, 0x8C, 0xC8)   # the web app's logo has a white "Atlas Copco" (for dark backgrounds); on the white
                                 # report page it is drawn in Atlas Copco blue instead
TEAL = "0B4F5C"
TITLE_TEAL = "0E5A66"
HINT_TEAL = "1A6E7A"
GREY = "666666"
CONFLICT_MARK = " (sources disagree)"
FOOTNOTE = ("Assessment and value blocks are drafts until final approval (CP4). \"to complete\" = no source yet. "
            "Every filled value links to its source.")
CONFIDENCE_RANK = {"high": 0, "medium": 1, "low": 2}

# Short names printed before each value (the template's questions are too long for the filled page).
SHORT = {
    "location": "Location", "founded": "Founded", "company_type": "Company type", "ceo": "CEO",
    "employees": "Employees", "revenue": "Yearly revenue", "investment": "Total investments",
    "investment_phase": "Investment phase", "investors": "Investors", "products_in_operation": "Products in operation",
    "looking_for": "Looking for", "patent_count": "Patents", "ip_people": "Employees with IP background",
    "main_product": "Main product", "other_products": "Other products", "target_market": "Target market",
    "customers": "Customers", "product_cost": "Product cost", "running_cost": "OPEX, maintenance, license",
    "production_capacity": "Production capacity", "operating_principle": "Operating principle",
    "efficiency": "Efficiency", "materials": "Materials", "operating_conditions": "Operating conditions",
    "lifetime": "Lifetime", "maintenance": "Service and maintenance", "advantages": "Main advantages",
    "competitive_advantage": "Competitive advantage", "business_model": "Business model",
    "business_conditions": "Good business potential when", "competitors": "Competitors",
    "disadvantages": "Main disadvantages", "weakness_fixable": "Weak points resolvable",
    "maturity": "Development stage", "collaboration_view": "Their view on collaboration",
    "collaboration_point": "Potential collaboration point", "threat_or_opportunity": "Threat or opportunity",
    "ac_products_fit": "AC products to improve it", "website": "Website", "contact": "Contact",
    "attachments": "Attachments",
}

# Page layout (inches, 13.33 x 7.5 slide): left column blocks, right column blocks, row heights.
LEFT = ("Business and ownership", "Technology", "Value for Atlas Copco")
RIGHT = ("Products, markets, finances", "Assessment by Atlas Copco", "Links")
ROW_H = (2.2, 1.95, 1.3)
TOP = 0.78
LABEL_W, BODY_W = 1.35, 4.95
FONT_PT = 8
LINE_IN = 0.137            # height of one 8 pt line, inches
CHARS_PER_INCH = 19.0      # 8 pt text
LIMITS = (160, 110, 80, 55, 35, 20)


# ---------- values ----------

def _usable(points: list) -> list:
    return [dp for dp in points or [] if _get(dp, "citation") != "rejected" and _get(dp, "domain_status") != "blocked"
            and _get(dp, "value")]


def _best(points: list) -> list:
    """Points of one field, best first: confirmed citations, then higher confidence."""
    return sorted(points, key=lambda dp: (_get(dp, "citation") != "confirmed",
                                          CONFIDENCE_RANK.get(_get(dp, "confidence"), 3)))


MAX_SEVERAL = 3          # distinct values shown for a field that can hold several (investors, products ...)


def _distinct_values(field_id: str, mine: list) -> list[str]:
    """The different values of one field, best first. A value that agrees with an earlier one ("Espoo" and
    "Espoo, Finland", "1,200" and "1200") is not listed twice; the fuller form of a place is kept."""
    kept: list[str] = []
    for dp in mine:
        value = str(_get(dp, "value"))
        for i, other in enumerate(kept):
            if _agree(field_id, value, other):
                if field_id == "location" and len(value) > len(other):
                    kept[i] = value
                break
        else:
            kept.append(value)
    return kept


def field_value(field: F.Field, points: list) -> tuple[str, Optional[str]]:
    """(text, source_url) for one research or links field.
    One-value fields (F.SINGLE_VALUE_IDS) with two different values show both, marked "sources disagree".
    Other fields list up to MAX_SEVERAL different values, best first."""
    mine = _best([dp for dp in points if _get(dp, "field_id") == field.field_id])
    if not mine:
        return F.TO_COMPLETE, None
    distinct = _distinct_values(field.field_id, mine)
    if F.is_single_value(field.field_id):
        text = " / ".join(distinct) + (CONFLICT_MARK if len(distinct) > 1 else "")
    else:
        text = "; ".join(distinct[:MAX_SEVERAL])
    return text, _get(mine[0], "source_url")


def build_parts(points: list, assessment=None, previous=None, today: Optional[str] = None,
                website: Optional[str] = None) -> dict:
    """{values, logo_path, product_image_path, versions} for Report(**...)."""
    usable = _usable(points)
    answers = dict(_get(assessment, "answers", {}) or {}) if assessment is not None else {}
    values: dict[str, str] = {}
    for f in F.FIELDS:
        if f.personal:
            values[f.field_id] = F.TO_COMPLETE
        elif f.filled_by == "assessment":
            values[f.field_id] = (answers.get(f.field_id) or F.TO_COMPLETE).strip() or F.TO_COMPLETE
        else:
            values[f.field_id] = field_value(f, usable)[0]
            if f.field_id == "website" and values[f.field_id] == F.TO_COMPLETE and website:
                values[f.field_id] = website  # no page said it, but the user gave the address
    versions = list(_get(previous, "versions", []) or []) if previous is not None else []
    if not versions:
        versions = [{"version": "Original", "changes": "First draft from collected sources",
                     "name_role": F.TO_COMPLETE, "date": today or date.today().isoformat()}]
    return {"values": values,
            "logo_path": _get(previous, "logo_path") if previous is not None else None,
            "product_image_path": _get(previous, "product_image_path") if previous is not None else None,
            "versions": versions}


def build(job):
    """Engine step: the Report for the job."""
    from atlas.v2.models import Report
    return Report(**build_parts(list(job.data_points), job.assessment, job.report,
                                website=getattr(job, "website", None)))


# ---------- page model shared by the PPTX and PDF ----------

def _title_pt(company: str) -> int:
    """Title size that keeps the company name on one line of the 9.5 inch title box: 28 pt up to 44 characters,
    then smaller (never below 14 pt)."""
    return 28 if len(company) <= 44 else max(14, int(28 * 44 / len(company)))


def _lines_needed(text: str, width_in: float) -> int:
    return max(1, math.ceil(len(text) / max(1.0, width_in * CHARS_PER_INCH)))


def block_lines(block: str, values: dict, sources: dict, width_in: float, capacity: int) -> list[tuple[str, str, Optional[str]]]:
    """[(label, value, url)] for one block, values shortened until the block fits `capacity` lines."""
    rows = [(SHORT[f.field_id], values.get(f.field_id) or F.TO_COMPLETE, sources.get(f.field_id))
            for f in F.by_block(block)]
    for limit in LIMITS:
        cut = [(label, truncate(v, limit), url) for label, v, url in rows]
        if sum(_lines_needed(f"{label}: {v}{' source' if url else ''}", width_in) for label, v, url in cut) <= capacity:
            return cut
    return [(label, truncate(v, LIMITS[-1]), url) for label, v, url in rows]


def sources_by_field(points: list) -> dict[str, str]:
    usable = _usable(points)
    out = {}
    for f in F.FIELDS:
        if f.personal or f.filled_by == "assessment":
            continue
        url = field_value(f, usable)[1]
        if url:
            out[f.field_id] = url
    return out


def _page_inputs(job):
    report = job.report or build(job)
    values = dict(_get(report, "values", {}) or {})
    sources = sources_by_field(list(job.data_points))
    trl = _get(job.assessment, "trl") if job.assessment is not None else None
    versions = list(_get(report, "versions", []) or [])
    return report, values, sources, trl, versions


def group_logo_png() -> Optional[bytes]:
    """The Atlas Copco Group logo for a white page: white pixels of the web app's logo turned blue."""
    if not GROUP_LOGO.is_file():
        return None
    from PIL import Image
    img = Image.open(GROUP_LOGO).convert("RGBA")
    px = img.load()
    for y in range(img.height):
        for x in range(img.width):
            r, g, b, a = px[x, y]
            if a and r > 235 and g > 235 and b > 235:
                px[x, y] = (*LOGO_BLUE, a)
    out = BytesIO()
    img.save(out, "PNG")
    return out.getvalue()


def wordmark_png(name: str) -> bytes:
    """The company name as a logo-shaped picture (teal text on white), used when no logo file exists, so the logo place
    is never empty and never says "Company Logo"."""
    from PIL import Image, ImageDraw, ImageFont
    scale, height = 3, 54
    font = None
    for face in ("seguisb.ttf", "segoeuib.ttf", "arialbd.ttf", "DejaVuSans-Bold.ttf"):
        try:
            font = ImageFont.truetype(face, 30 * scale)
            break
        except OSError:
            continue
    font = font or ImageFont.load_default()
    probe = ImageDraw.Draw(Image.new("RGB", (1, 1)))
    left, top, right, bottom = probe.textbbox((0, 0), name, font=font)
    img = Image.new("RGB", (right - left + 16 * scale, height * scale), "white")
    ImageDraw.Draw(img).text((8 * scale - left, (height * scale - (bottom - top)) // 2 - top), name, font=font,
                             fill=tuple(int(TEAL[i:i + 2], 16) for i in (0, 2, 4)))
    out = BytesIO()
    img.save(out, "PNG")
    return out.getvalue()


def company_logo(job, report=None) -> bytes:
    """Always a picture: the report's own logo file, else the logo folder (Final_UI/src/logos), else the name as a wordmark."""
    own = _image_bytes(_get(report, "logo_path")) if report is not None else None
    if own:
        return own
    try:
        from atlas.report.logos import file_logo
        found = file_logo(job.company)
    except Exception:
        found = None
    return found or wordmark_png(job.company)


def _image_bytes(path: Optional[str]) -> Optional[bytes]:
    if not path:
        return None
    p = Path(path)
    return p.read_bytes() if p.is_file() else None


def _hint_width(block: str) -> float:
    return 1.3 if block in F.BLOCK_ATTACHMENTS or block == "Products, markets, finances" else 0.0


# ---------- PPTX ----------

def _pptx(job) -> bytes:
    from pptx import Presentation
    from pptx.dml.color import RGBColor
    from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
    from pptx.enum.shapes import MSO_SHAPE
    from pptx.util import Inches, Pt

    report, values, sources, trl, versions = _page_inputs(job)
    teal, title_teal, hint, grey = (RGBColor.from_string(c) for c in (TEAL, TITLE_TEAL, HINT_TEAL, GREY))
    white = RGBColor(0xFF, 0xFF, 0xFF)

    prs = Presentation()
    prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
    s = prs.slides.add_slide(prs.slide_layouts[6])

    def text(x, y, w, h, value, size, bold=False, italic=False, color=None, align=None, anchor=None):
        tf = s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h)).text_frame
        tf.word_wrap = True
        if anchor:
            tf.vertical_anchor = anchor
        tf.text = value
        p = tf.paragraphs[0]
        if align:
            p.alignment = align
        r = p.runs[0]
        r.font.size, r.font.bold, r.font.italic = Pt(size), bold, italic
        if color is not None:
            r.font.color.rgb = color
        return tf

    text(0.35, 0.08, 9.5, 0.6, job.company, _title_pt(job.company), bold=True, color=title_teal)
    logo = company_logo(job, report)
    from PIL import Image as _PIL
    lw, lh = _PIL.open(BytesIO(logo)).size
    box_w, box_h = 2.4, 0.55   # fits inside the top right corner without touching the title
    h = min(box_h, box_w * lh / max(lw, 1))
    w = h * lw / max(lh, 1)
    s.shapes.add_picture(BytesIO(logo), Inches(13.0 - w), Inches(0.12 + (box_h - h) / 2), width=Inches(w), height=Inches(h))

    outer = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.3), Inches(TOP - 0.04),
                               Inches(2 * (LABEL_W + BODY_W) + 0.12), Inches(sum(ROW_H) + 0.08))
    outer.fill.background()
    outer.line.color.rgb, outer.line.width = teal, Pt(1)

    for col, blocks in enumerate((LEFT, RIGHT)):
        x = 0.35 + col * (LABEL_W + BODY_W + 0.05)
        y = TOP
        for block, h in zip(blocks, ROW_H):
            label = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(LABEL_W), Inches(h - 0.05))
            label.fill.solid()
            label.fill.fore_color.rgb = teal
            label.line.fill.background()
            tf = label.text_frame
            tf.word_wrap, tf.vertical_anchor = True, MSO_ANCHOR.MIDDLE
            tf.text = F.BLOCK_LABELS[block]
            for r in tf.paragraphs[0].runs:
                r.font.size, r.font.bold, r.font.color.rgb = Pt(11), True, white

            hint_w = _hint_width(block)
            body_w = BODY_W - hint_w - 0.1
            capacity = int((h - 0.12) / LINE_IN)
            body = s.shapes.add_textbox(Inches(x + LABEL_W + 0.05), Inches(y), Inches(body_w), Inches(h - 0.05))
            tf = body.text_frame
            tf.word_wrap = True
            for n, (name, value, url) in enumerate(block_lines(block, values, sources, body_w - 0.15, capacity)):
                p = tf.paragraphs[0] if n == 0 else tf.add_paragraph()
                r = p.add_run()
                r.text = f"▪ {name}: "
                r.font.size, r.font.bold = Pt(FONT_PT), True
                r = p.add_run()
                r.text = value
                r.font.size = Pt(FONT_PT)
                if value == F.TO_COMPLETE:
                    r.font.italic, r.font.color.rgb = True, grey
                if url:
                    link = p.add_run()
                    link.text = " source"
                    link.font.size = Pt(FONT_PT - 1.5)
                    link.hyperlink.address = url
            hx = x + LABEL_W + 0.05 + body_w
            if block in F.BLOCK_ATTACHMENTS:
                tf = text(hx, y + 0.35, hint_w, 0.9, "Attachments:", 7, color=hint)
                p = tf.add_paragraph()
                r = p.add_run()
                r.text = F.BLOCK_ATTACHMENTS[block]
                r.font.size, r.font.color.rgb = Pt(7), hint
            if block == "Products, markets, finances":
                picture = _image_bytes(_get(report, "product_image_path"))
                if picture:
                    s.shapes.add_picture(BytesIO(picture), Inches(hx), Inches(y + 0.25), width=Inches(hint_w - 0.05))
                else:
                    text(hx, y + 0.8, hint_w, 0.4, F.PAGE["product_picture"], 7, color=hint, align=PP_ALIGN.CENTER)
            line = s.shapes.add_connector(1, Inches(x), Inches(y + h - 0.02), Inches(x + LABEL_W + BODY_W),
                                          Inches(y + h - 0.02))
            line.line.color.rgb = teal
            y += h

    base = TOP + sum(ROW_H) + 0.12
    # TRL scale: nine boxes, the assessed level filled
    text(0.35, base, 1.3, 0.3, F.PAGE["trl_scale"], 14, italic=True)
    for lvl in range(1, 10):
        box = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.35 + (lvl - 1) * 0.27), Inches(base + 0.38),
                                 Inches(0.25), Inches(0.25))
        box.line.color.rgb = teal
        if trl == lvl:
            box.fill.solid()
            box.fill.fore_color.rgb = teal
        else:
            box.fill.background()
        tf = box.text_frame
        tf.text = str(lvl)
        r = tf.paragraphs[0].runs[0]
        r.font.size, r.font.bold = Pt(8), True
        r.font.color.rgb = white if trl == lvl else teal
        tf.paragraphs[0].alignment = PP_ALIGN.CENTER
    text(0.35, base + 0.66, 2.6, 0.25, f"TRL {trl}" if trl else f"TRL: {F.TO_COMPLETE}", 8, italic=trl is None,
         color=grey if trl is None else None)

    # version table
    shown = versions[-3:]
    rows, cols = 1 + max(1, len(shown)), 4
    table = s.shapes.add_table(rows, cols, Inches(3.3), Inches(base), Inches(6.6), Inches(0.22 * rows)).table
    for c, (head, width) in enumerate(zip(F.PAGE["version_columns"], (1.5, 2.3, 1.8, 1.0))):
        table.columns[c].width = Inches(width)
        cell = table.cell(0, c)
        cell.text = head
        cell.fill.solid()
        cell.fill.fore_color.rgb = teal
        r = cell.text_frame.paragraphs[0].runs[0]
        r.font.size, r.font.bold, r.font.color.rgb = Pt(7.5), True, white
    for i, v in enumerate(shown or [{}], start=1):
        for c, key in enumerate(("version", "changes", "name_role", "date")):
            cell = table.cell(i, c)
            cell.text = truncate(str(_get(v, key, "") or ""), 60)
            cell.fill.solid()
            cell.fill.fore_color.rgb = RGBColor(0xEE, 0xEE, 0xEE)
            for r in cell.text_frame.paragraphs[0].runs:
                r.font.size = Pt(7)

    group = group_logo_png()
    if group:
        s.shapes.add_picture(BytesIO(group), Inches(10.9), Inches(base + 0.05), height=Inches(0.55))
    else:
        text(10.6, base + 0.1, 2.4, 0.4, F.PAGE["group_logo"], 14, bold=True, color=teal, align=PP_ALIGN.RIGHT)
    text(0.35, 7.22, 12.6, 0.25, FOOTNOTE, 7, italic=True, color=grey)

    out = BytesIO()
    prs.save(out)
    return out.getvalue()


# ---------- PDF ----------

def _pdf(job) -> bytes:
    from xml.sax.saxutils import escape, quoteattr

    from reportlab.lib import colors
    from reportlab.lib.pagesizes import landscape, A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import cm
    from reportlab.platypus import Image, KeepInFrame, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    report, values, sources, trl, versions = _page_inputs(job)
    teal, hint_c, grey = (colors.HexColor("#" + c) for c in (TEAL, HINT_TEAL, GREY))
    base = getSampleStyleSheet()["BodyText"]
    title = ParagraphStyle("T", parent=base, fontName="Helvetica-Bold", fontSize=22, leading=26,
                           textColor=colors.HexColor("#" + TITLE_TEAL))
    label = ParagraphStyle("L", parent=base, fontName="Helvetica-Bold", fontSize=9, leading=11, textColor=colors.white)
    body = ParagraphStyle("B", parent=base, fontSize=7, leading=8.6, spaceBefore=0, spaceAfter=0.6,
                          leftIndent=7, bulletIndent=0, bulletFontSize=6)
    hint = ParagraphStyle("H", parent=base, fontSize=6.3, leading=7.6, textColor=hint_c)
    small = ParagraphStyle("S", parent=base, fontSize=6.5, leading=8)
    foot = ParagraphStyle("F", parent=base, fontSize=6.3, leading=7.5, textColor=grey)

    page_w, page_h = landscape(A4)
    margin = 0.8 * cm
    frame_w = page_w - 2 * margin
    label_w = 2.9 * cm
    hint_w = 3.0 * cm
    body_w = (frame_w - 2 * label_w) / 2
    row_h = (6.0 * cm, 5.1 * cm, 3.4 * cm)

    def block_cell(block: str, height: float):
        width_in = (body_w - (hint_w if _hint_width(block) else 0)) / 72 - 0.2
        capacity = int((height - 8) / 9.2)
        paras = []
        for name, value, url in block_lines(block, values, sources, width_in * 8 / 7, capacity):
            v = escape(value)
            if value == F.TO_COMPLETE:
                v = f'<font color="#{GREY}"><i>{v}</i></font>'
            link = f' <a href={quoteattr(url)} color="#0072B2"><font size="5.5">source</font></a>' if url else ""
            paras.append(Paragraph(f"<b>{escape(name)}:</b> {v}{link}", body, bulletText="\u2022"))
        main = KeepInFrame(body_w - (hint_w if _hint_width(block) else 0) - 6, height - 6, paras, mode="shrink")
        if not _hint_width(block):
            return main
        side = []
        if block in F.BLOCK_ATTACHMENTS:
            side += [Paragraph("Attachments:", hint), Paragraph(escape(F.BLOCK_ATTACHMENTS[block]), hint)]
        if block == "Products, markets, finances":
            picture = _image_bytes(_get(report, "product_image_path"))
            if picture:
                img = Image(BytesIO(picture))
                ratio = img.imageHeight / float(img.imageWidth or 1)
                img.drawWidth, img.drawHeight = hint_w - 8, (hint_w - 8) * ratio
                side.append(KeepInFrame(hint_w - 6, height - 10, [img], mode="shrink"))
            else:
                side.append(Paragraph(F.PAGE["product_picture"], hint))
        t = Table([[main, side]], colWidths=[body_w - hint_w, hint_w])
        t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0)]))
        return t

    img = Image(BytesIO(company_logo(job, report)))
    ratio = img.imageHeight / float(img.imageWidth or 1)
    img.drawHeight = min(1.2 * cm, 5 * cm * ratio) if ratio else 1.2 * cm
    img.drawWidth = img.drawHeight / ratio if ratio else 5 * cm
    img.hAlign = "RIGHT"
    logo_cell = img
    head = Table([[Paragraph(escape(job.company), title), logo_cell]], colWidths=[frame_w - 6 * cm, 6 * cm])
    head.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("ALIGN", (1, 0), (1, 0), "RIGHT")]))

    rows = [[Paragraph(escape(F.BLOCK_LABELS[l]), label), block_cell(l, h),
             Paragraph(escape(F.BLOCK_LABELS[r]), label), block_cell(r, h)] for l, r, h in zip(LEFT, RIGHT, row_h)]
    grid = Table(rows, colWidths=[label_w, body_w, label_w, body_w], rowHeights=row_h)
    grid.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, -1), teal), ("BACKGROUND", (2, 0), (2, -1), teal),
        ("VALIGN", (0, 0), (0, -1), "MIDDLE"), ("VALIGN", (2, 0), (2, -1), "MIDDLE"),
        ("VALIGN", (1, 0), (1, -1), "TOP"), ("VALIGN", (3, 0), (3, -1), "TOP"),
        ("BOX", (0, 0), (-1, -1), 1, teal), ("LINEBELOW", (0, 0), (-1, -2), 0.8, teal),
        ("LINEAFTER", (1, 0), (1, -1), 0.8, teal),
        ("LEFTPADDING", (0, 0), (-1, -1), 4), ("RIGHTPADDING", (0, 0), (-1, -1), 4), ("TOPPADDING", (0, 0), (-1, -1), 3),
    ]))

    trl_cells = [[Paragraph(str(l), ParagraphStyle(f"t{l}", parent=small, alignment=1,
                                                    textColor=colors.white if trl == l else teal,
                                                    fontName="Helvetica-Bold")) for l in range(1, 10)]]
    scale = Table(trl_cells, colWidths=[0.6 * cm] * 9, rowHeights=[0.5 * cm])
    style = [("BOX", (0, 0), (-1, -1), 0.6, teal), ("INNERGRID", (0, 0), (-1, -1), 0.6, teal),
             ("VALIGN", (0, 0), (-1, -1), "MIDDLE")]
    if trl:
        style.append(("BACKGROUND", (trl - 1, 0), (trl - 1, 0), teal))
    scale.setStyle(TableStyle(style))
    trl_block = [Paragraph(f'<i>{F.PAGE["trl_scale"]}</i>', ParagraphStyle("TS", parent=base, fontSize=12, leading=15,
                                                                         spaceAfter=3)), scale,
                 Paragraph(f"TRL {trl}" if trl else f"<i>TRL: {F.TO_COMPLETE}</i>", small)]

    vrows = [[Paragraph(f"<b>{escape(h)}</b>", ParagraphStyle("VH", parent=small, textColor=colors.white))
              for h in F.PAGE["version_columns"]]]
    for v in versions[-3:] or [{}]:
        vrows.append([Paragraph(escape(truncate(str(_get(v, k, "") or ""), 60)), small)
                      for k in ("version", "changes", "name_role", "date")])
    vt = Table(vrows, colWidths=[3.2 * cm, 5.2 * cm, 4.6 * cm, 2.4 * cm])
    vt.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), teal), ("BACKGROUND", (0, 1), (-1, -1), colors.HexColor("#EEEEEE")),
                            ("GRID", (0, 0), (-1, -1), 0.4, colors.white), ("VALIGN", (0, 0), (-1, -1), "MIDDLE")]))
    group_png = group_logo_png()
    group = (Image(BytesIO(group_png), width=4 * cm, height=4 * cm * 234 / 800) if group_png
             else Paragraph(f"<b>{F.PAGE['group_logo']}</b>", small))
    bottom = Table([[trl_block, vt, group]], colWidths=[6.2 * cm, frame_w - 11.2 * cm, 5 * cm])
    bottom.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("ALIGN", (2, 0), (2, 0), "RIGHT"),
                                ("ALIGN", (1, 0), (1, 0), "CENTER")]))

    out = BytesIO()
    doc = SimpleDocTemplate(out, pagesize=landscape(A4), leftMargin=margin, rightMargin=margin,
                            topMargin=0.6 * cm, bottomMargin=0.5 * cm, title=f"{job.company}: market scouting report")
    story = [head, Spacer(1, 4), grid, Spacer(1, 5), bottom, Spacer(1, 2), Paragraph(escape(FOOTNOTE), foot)]
    doc.build([KeepInFrame(frame_w, page_h - 1.2 * cm, story, mode="shrink")])
    return out.getvalue()


# ---------- DOCX research brief (Task 6) ----------

def _docx(job) -> bytes:
    try:
        from docx import Document
        from docx.shared import Pt
    except ImportError as exc:
        raise RuntimeError("python-docx is not installed; run: pip install -r requirements.txt") from exc

    report, values, sources, trl, versions = _page_inputs(job)
    points = list(job.data_points)
    usable = _usable(points)
    doc = Document()
    doc.styles["Normal"].font.size = Pt(10)
    try:
        from docx.shared import Cm
        doc.add_picture(BytesIO(company_logo(job, report)), height=Cm(1.2))
    except Exception:  # a logo problem must never stop the brief
        pass
    doc.add_heading(f"{job.company}: primary research brief", level=0)
    doc.add_paragraph(f"Prepared {date.today().isoformat()}. Draft for the Atlas Copco reviewer. "
                      f"Every value below comes from the listed source; \"{F.TO_COMPLETE}\" means no source yet.")

    for block in F.BLOCKS:
        doc.add_heading(F.BLOCK_LABELS[block], level=1)
        table = doc.add_table(rows=1, cols=3)
        table.style = "Light Grid Accent 1"
        for cell, head in zip(table.rows[0].cells, ("Question", "Answer", "Source")):
            cell.text = head
        for f in F.by_block(block):
            row = table.add_row().cells
            row[0].text = f.question
            row[1].text = values.get(f.field_id) or F.TO_COMPLETE
            row[2].text = sources.get(f.field_id, "")

    doc.add_heading("Technology readiness (TRL)", level=1)
    reason = _get(job.assessment, "trl_reason", "") if job.assessment is not None else ""
    doc.add_paragraph(f"TRL {trl}" if trl else f"TRL: {F.TO_COMPLETE}")
    if reason:
        doc.add_paragraph(reason)

    doc.add_heading("Conflicts", level=1)
    conflicts = [dp for dp in usable if _get(dp, "conflict")]
    if conflicts:
        for dp in conflicts:
            doc.add_paragraph(f"{SHORT.get(_get(dp, 'field_id'), _get(dp, 'field_id'))}: {_get(dp, 'value')} "
                              f"({_get(dp, 'source_url')})", style="List Bullet")
    else:
        doc.add_paragraph("No conflicting values.")

    doc.add_heading("Points not used", level=1)
    skipped = unused_reasons(points)
    if skipped:
        for item in skipped:
            doc.add_paragraph(f"{SHORT.get(item['field_id'], item['field_id'])}: {item['reason']} "
                              f"({item['source_url']})", style="List Bullet")
    else:
        doc.add_paragraph("None. Every data point is used.")

    doc.add_heading("Sources", level=1)
    table = doc.add_table(rows=1, cols=5)
    table.style = "Light Grid Accent 1"
    for cell, head in zip(table.rows[0].cells, ("Field", "Value", "Quote", "Source", "Status")):
        cell.text = head
    for dp in usable:
        row = table.add_row().cells
        row[0].text = SHORT.get(_get(dp, "field_id"), _get(dp, "field_id"))
        row[1].text = str(_get(dp, "value"))
        row[2].text = str(_get(dp, "quote") or "")
        row[3].text = f"{_get(dp, 'source_url')} ({_get(dp, 'source_date') or 'no date'})"
        row[4].text = f"{_get(dp, 'confidence')}, {_get(dp, 'domain_status')}, citation {_get(dp, 'citation')}"

    doc.add_heading("Open items", level=1)
    open_items = [f for f in F.FIELDS if (values.get(f.field_id) or F.TO_COMPLETE) == F.TO_COMPLETE]
    for f in open_items:
        note = " (personal data: waits for Atlas Copco's confirmation)" if f.personal else ""
        doc.add_paragraph(f"{F.BLOCK_LABELS[f.block]}: {f.question}{note}", style="List Bullet")
    if not open_items:
        doc.add_paragraph("None.")

    doc.add_heading("Document versions", level=1)
    vt = doc.add_table(rows=1, cols=4)
    vt.style = "Light Grid Accent 1"
    for cell, head in zip(vt.rows[0].cells, F.PAGE["version_columns"]):
        cell.text = head
    for v in versions:
        row = vt.add_row().cells
        for cell, key in zip(row, ("version", "changes", "name_role", "date")):
            cell.text = str(_get(v, key, "") or "")

    out = BytesIO()
    doc.save(out)
    return out.getvalue()


def export(job, fmt: str) -> bytes:
    """Engine step: the report as PPTX or PDF (one page), or the research brief as DOCX."""
    if fmt == "pptx":
        return _pptx(job)
    if fmt == "pdf":
        return _pdf(job)
    if fmt == "docx":
        return _docx(job)
    raise ValueError(f"unknown format {fmt!r}; use pptx, pdf or docx")
