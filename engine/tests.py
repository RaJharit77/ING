import io
import os
import tempfile

from django.test import SimpleTestCase
from docx import Document as DocxDocument
from reportlab.pdfgen import canvas

from engine import LANGUAGES, TranslationResult, translate_file, validate_language
from engine.extraction import extract_pdf, split_paragraphs
from engine.pipeline import is_translatable
from engine.translation import LibreTranslate


class FakeTranslator:
    def __init__(self, prefix="[FR] "):
        self.prefix = prefix
        self.calls = []

    def translate(self, text):
        self.calls.append(text)
        return f"{self.prefix}{text}"


def make_pdf(text="Goedemorgen, dit is een testdocument.") -> bytes:
    buffer = io.BytesIO()
    pdf = canvas.Canvas(buffer)
    pdf.drawString(72, 750, text)
    pdf.save()
    return buffer.getvalue()


def make_docx(text="Goedemorgen, dit is een testdocument.") -> bytes:
    document = DocxDocument()
    document.add_heading("Titre", level=1)
    document.add_paragraph(text)
    table = document.add_table(rows=2, cols=2)
    table.cell(0, 0).text = "Nom"
    table.cell(0, 1).text = "Valeur"
    table.cell(1, 0).text = "Total"
    table.cell(1, 1).text = "42"
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


class LanguageTests(SimpleTestCase):
    def test_languages_cover_major_languages(self):
        for code in ("en", "nl", "de", "es", "it", "pt", "ru", "ar", "zh", "ja", "tr", "pl", "uk", "hi"):
            self.assertIn(code, LANGUAGES)

    def test_validate_language(self):
        self.assertTrue(validate_language("fr"))
        self.assertTrue(validate_language("auto"))
        self.assertFalse(validate_language("xx"))


class ExtractionTests(SimpleTestCase):
    def test_is_translatable(self):
        self.assertTrue(is_translatable("Bonjour le monde"))
        self.assertFalse(is_translatable("12-345,67"))
        self.assertFalse(is_translatable("ab"))

    def test_split_paragraphs_merges_lowercase_continuation(self):
        self.assertEqual(
            split_paragraphs("Fin de phrase.\nNouveau paragraphe"),
            ["Fin de phrase.", "Nouveau paragraphe"],
        )
        self.assertEqual(
            split_paragraphs("Phrase en\nprose continue"),
            ["Phrase en prose continue"],
        )

    def test_extract_pdf_finds_blocks(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "in.pdf")
            with open(path, "wb") as fh:
                fh.write(make_pdf())
            document = extract_pdf(path)
        self.assertEqual(document.page_count, 1)
        self.assertTrue(any("Goedemorgen" in block.text for block in document.blocks))


class PipelineTests(SimpleTestCase):
    def test_translate_pdf(self):
        with tempfile.TemporaryDirectory() as tmp:
            input_path = os.path.join(tmp, "in.pdf")
            output_path = os.path.join(tmp, "out.pdf")
            with open(input_path, "wb") as fh:
                fh.write(make_pdf())
            translator = FakeTranslator()
            result = translate_file(input_path, output_path, translator=translator)
            self.assertEqual(result.output_format, "pdf")
            self.assertEqual(result.page_count, 1)
            self.assertGreater(result.block_count, 0)
            with open(output_path, "rb") as fh:
                self.assertEqual(fh.read(4), b"%PDF")
            self.assertTrue(any("Goedemorgen" in call for call in translator.calls))

    def test_translate_docx(self):
        with tempfile.TemporaryDirectory() as tmp:
            input_path = os.path.join(tmp, "in.docx")
            output_path = os.path.join(tmp, "out.docx")
            with open(input_path, "wb") as fh:
                fh.write(make_docx())
            translator = FakeTranslator()
            result = translate_file(input_path, output_path, translator=translator)
            self.assertEqual(result.output_format, "docx")
            self.assertGreater(result.block_count, 0)
            translated = DocxDocument(output_path)
            texts = [p.text for p in translated.paragraphs if p.text.strip()]
            self.assertTrue(any(text.startswith("[FR] ") for text in texts))
            cells = [c.text for row in translated.tables[0].rows for c in row.cells]
            self.assertIn("[FR] Nom", cells)
            self.assertIn("42", cells)

    def test_translate_file_rejects_unknown_format(self):
        with tempfile.TemporaryDirectory() as tmp:
            input_path = os.path.join(tmp, "in.txt")
            with open(input_path, "w") as fh:
                fh.write("hello")
            with self.assertRaises(ValueError):
                translate_file(input_path, os.path.join(tmp, "out.txt"), translator=FakeTranslator())


class LibreTranslateTests(SimpleTestCase):
    def test_splits_long_text_on_sentence_boundaries(self):
        translator = LibreTranslate()
        long_text = ". ".join(f"Phrase numéro {i} assez longue pour compter" for i in range(200))
        chunks = translator._split(long_text)
        self.assertTrue(all(len(chunk) <= translator.chunk_size for chunk in chunks))
        self.assertEqual(". ".join(chunks), long_text)
