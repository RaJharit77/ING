from dataclasses import dataclass, field

import pdfplumber
from docx import Document as DocxDocument

TABLE_STRATEGIES = (
    {"vertical_strategy": "lines_strict", "horizontal_strategy": "lines_strict"},
    {"vertical_strategy": "text", "horizontal_strategy": "text"},
)


@dataclass
class TextBlock:
    text: str
    page: int


@dataclass
class TableBlock:
    rows: list[list[str]]
    page: int


@dataclass
class ExtractedDocument:
    blocks: list = field(default_factory=list)
    page_count: int = 0

    @property
    def block_count(self) -> int:
        return len(self.blocks)


def extract_pdf(path: str, detect_tables: bool = True) -> ExtractedDocument:
    document = ExtractedDocument()
    with pdfplumber.open(path) as pdf:
        document.page_count = len(pdf.pages)
        for page_number, page in enumerate(pdf.pages, start=1):
            tables = _find_tables(page) if detect_tables else []
            text = _text_outside_tables(page, tables)
            document.blocks.extend(
                TextBlock(text=paragraph, page=page_number)
                for paragraph in split_paragraphs(text)
            )
            document.blocks.extend(
                TableBlock(rows=rows, page=page_number) for rows, _ in tables
            )
    return document


def _find_tables(page) -> list[tuple[list[list[str]], tuple]]:
    for settings in TABLE_STRATEGIES:
        try:
            found = page.find_tables(table_settings=settings)
        except Exception:
            found = []
        tables = [(_clean_rows(t.extract()), t.bbox) for t in found]
        tables = [(rows, bbox) for rows, bbox in tables if is_real_table(rows)]
        if tables:
            return tables
    return []


def _clean_rows(raw_rows) -> list[list[str]]:
    return [[(cell or "").strip() for cell in row] for row in raw_rows]


def is_real_table(rows: list[list[str]]) -> bool:
    non_empty = sum(1 for row in rows for cell in row if cell)
    return non_empty >= 2


def _text_outside_tables(page, tables) -> str:
    for _, bbox in tables:
        page = page.outside_bbox(bbox)
    return page.extract_text() or ""


def split_paragraphs(raw_text: str) -> list[str]:
    if not raw_text.strip():
        return []
    lines = [line.strip() for line in raw_text.split("\n") if line.strip()]
    paragraphs = []
    buffer = lines[0]
    for line in lines[1:]:
        if not buffer.rstrip().endswith((".", ":", ";", "!", "?")) and line[:1].islower():
            buffer += " " + line
        else:
            paragraphs.append(buffer)
            buffer = line
    paragraphs.append(buffer)
    return paragraphs


def iter_docx_paragraphs(document: DocxDocument):
    for paragraph in document.paragraphs:
        yield paragraph
    for table in document.tables:
        for row in table.rows:
            for cell in row.cells:
                yield from cell.paragraphs
