import os
from dataclasses import dataclass

from docx import Document as load_docx

from .extraction import ExtractedDocument, extract_pdf, iter_docx_paragraphs
from .languages import AUTO_DETECT
from .rendering import build_pdf
from .translation import DEFAULT_URL, LibreTranslate, Translator

SUPPORTED_EXTENSIONS = (".pdf", ".docx")

_SKIP_PATTERN = str.maketrans("", "", "-,. ")


@dataclass
class TranslationResult:
    output_path: str
    output_format: str
    page_count: int | None
    block_count: int


def translate_file(
    input_path: str,
    output_path: str,
    source: str = AUTO_DETECT,
    translator: Translator | None = None,
    detect_tables: bool = True,
    title: str | None = None,
    translate_url: str | None = None,
    api_key: str | None = None,
) -> TranslationResult:
    extension = os.path.splitext(input_path)[1].lower()
    if extension not in SUPPORTED_EXTENSIONS:
        raise ValueError(f"Format non supporté: {extension}. Formats acceptés: PDF, DOCX.")

    translator = translator or _default_translator(source, translate_url, api_key)

    if extension == ".pdf":
        return _translate_pdf(input_path, output_path, translator, detect_tables, title)
    return _translate_docx(input_path, output_path, translator)


def _default_translator(source: str, translate_url: str | None, api_key: str | None) -> Translator:
    return LibreTranslate(
        source=source,
        url=translate_url or os.environ.get("TRANSLATE_URL") or DEFAULT_URL,
        api_key=api_key or os.environ.get("TRANSLATE_API_KEY"),
    )


def _translate_pdf(
    input_path: str,
    output_path: str,
    translator: Translator,
    detect_tables: bool,
    title: str | None,
) -> TranslationResult:
    document: ExtractedDocument = extract_pdf(input_path, detect_tables=detect_tables)
    for block in document.blocks:
        if hasattr(block, "text"):
            block.text = translate_text(translator, block.text)
        else:
            block.rows = [
                [translate_text(translator, cell) if cell else cell for cell in row]
                for row in block.rows
            ]
    build_pdf(document.blocks, output_path, title=title)
    return TranslationResult(output_path, "pdf", document.page_count, document.block_count)


def _translate_docx(input_path: str, output_path: str, translator: Translator) -> TranslationResult:
    document = load_docx(input_path)
    block_count = 0
    for paragraph in iter_docx_paragraphs(document):
        original = paragraph.text.strip()
        if not is_translatable(original):
            continue
        paragraph.text = translator.translate(original)
        block_count += 1
    document.save(output_path)
    return TranslationResult(output_path, "docx", None, block_count)


def translate_text(translator: Translator, text: str) -> str:
    if is_translatable(text):
        return translator.translate(text)
    return text


def is_translatable(text: str) -> bool:
    stripped = text.strip()
    if len(stripped) <= 2:
        return False
    return not stripped.translate(_SKIP_PATTERN).isnumeric()
