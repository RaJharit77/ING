from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from .extraction import TableBlock, TextBlock

HEADER_COLOR = colors.HexColor("#444444")
GRID_COLOR = colors.HexColor("#cccccc")
PAGE_MARKER_COLOR = colors.HexColor("#999999")


def build_pdf(blocks, output_path: str, title: str | None = None) -> None:
    styles = _styles()
    doc = SimpleDocTemplate(
        output_path,
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
        title=title or "Document traduit",
    )
    story = []
    if title:
        story.append(Paragraph(_escape(title), styles["title"]))
        story.append(Spacer(1, 4 * mm))

    previous_page = None
    for block in blocks:
        if block.page != previous_page:
            previous_page = block.page
            story.append(Paragraph(f"— Page {block.page} —", styles["page_marker"]))
        story.extend(_render_block(block, styles, doc.width))

    doc.build(story)


def _render_block(block, styles, available_width) -> list:
    if isinstance(block, TextBlock):
        if not block.text.strip():
            return []
        return [Paragraph(_escape(block.text), styles["para"])]
    if isinstance(block, TableBlock):
        return [_render_table(block, styles, available_width), Spacer(1, 4 * mm)]
    return []


def _render_table(block: TableBlock, styles, available_width) -> Table:
    if not block.rows:
        return Spacer(1, 0)
    n_cols = max(len(row) for row in block.rows)
    wrapped = [
        [Paragraph(_escape(cell), styles["header" if i == 0 else "cell"]) for cell in _padded(row, n_cols)]
        for i, row in enumerate(block.rows)
    ]
    table = Table(
        wrapped,
        colWidths=[available_width / n_cols] * n_cols,
        repeatRows=1 if len(wrapped) > 1 else 0,
    )
    table.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), HEADER_COLOR),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("GRID", (0, 0), (-1, -1), 0.4, GRID_COLOR),
            ("LEFTPADDING", (0, 0), (-1, -1), 4),
            ("RIGHTPADDING", (0, 0), (-1, -1), 4),
            ("TOPPADDING", (0, 0), (-1, -1), 3),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ])
    )
    return table


def _padded(row, size: int) -> list[str]:
    return row + [""] * (size - len(row))


def _styles() -> dict:
    base = getSampleStyleSheet()
    return {
        "title": ParagraphStyle("doc_title", parent=base["Title"], fontSize=16, spaceAfter=10),
        "para": ParagraphStyle(
            "doc_para", parent=base["Normal"], fontSize=10, leading=14, spaceAfter=8, alignment=TA_LEFT
        ),
        "page_marker": ParagraphStyle(
            "page_marker", parent=base["Normal"], fontSize=7.5, textColor=PAGE_MARKER_COLOR,
            spaceBefore=14, spaceAfter=4,
        ),
        "cell": ParagraphStyle("table_cell", parent=base["Normal"], fontSize=8.5, leading=11),
        "header": ParagraphStyle(
            "table_header", parent=base["Normal"], fontSize=8.5, leading=11,
            textColor=colors.white, fontName="Helvetica-Bold",
        ),
    }


def _escape(text: str) -> str:
    text = (text or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return text.replace("\n", "<br/>")
