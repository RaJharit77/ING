import tempfile
import unittest.mock as mock

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

import engine.tests as engine_fixtures
from engine import LANGUAGES

from .forms import TranslationForm


def pdf_upload(name="doc.pdf"):
    return SimpleUploadedFile(name, engine_fixtures.make_pdf())


def docx_upload(name="doc.docx"):
    return SimpleUploadedFile(name, engine_fixtures.make_docx())


class TranslationFormTests(TestCase):
    def test_rejects_unsupported_format(self):
        form = TranslationForm(
            {"source_lang": "auto"},
            {"document": SimpleUploadedFile("doc.txt", b"hello")},
        )
        self.assertFalse(form.is_valid())
        self.assertIn("document", form.errors)

    def test_accepts_pdf_and_languages(self):
        form = TranslationForm(
            {"source_lang": "nl"},
            {"document": pdf_upload()},
        )
        self.assertTrue(form.is_valid(), form.errors)

    def test_rejects_unknown_language(self):
        form = TranslationForm(
            {"source_lang": "xx"},
            {"document": pdf_upload()},
        )
        self.assertFalse(form.is_valid())
        self.assertIn("source_lang", form.errors)


class HomeViewTests(TestCase):
    def test_get_shows_form(self):
        response = self.client.get(reverse("home"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Traduire vers le français")
        self.assertContains(response, "Détection automatique")

    @override_settings(TRANSLATE_URL=None)
    def test_post_pdf_returns_translated_file(self):
        with mock.patch("translator.views.translate_file") as translate:
            translate.side_effect = _fake_translate
            response = self.client.post(
                reverse("home"),
                {"source_lang": "auto", "document": pdf_upload("rapport.pdf")},
            )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/pdf")
        self.assertIn('filename="rapport_fr.pdf"', response["Content-Disposition"])
        self.assertTrue(b"".join(response.streaming_content).startswith(b"%PDF"))

    def test_post_docx_returns_translated_file(self):
        with mock.patch("translator.views.translate_file") as translate:
            translate.side_effect = _fake_translate
            response = self.client.post(
                reverse("home"),
                {"source_lang": "nl", "document": docx_upload("note.docx")},
            )
        self.assertEqual(response.status_code, 200)
        self.assertIn('filename="note_fr.docx"', response["Content-Disposition"])

    def test_post_invalid_file_returns_400(self):
        response = self.client.post(
            reverse("home"),
            {"source_lang": "auto", "document": SimpleUploadedFile("x.txt", b"nope")},
        )
        self.assertEqual(response.status_code, 400)

    def test_translation_error_returns_502(self):
        with mock.patch("translator.views.translate_file") as translate:
            from engine import TranslationError

            translate.side_effect = TranslationError("boom")
            response = self.client.post(
                reverse("home"),
                {"source_lang": "auto", "document": pdf_upload()},
            )
        self.assertEqual(response.status_code, 502)
        self.assertContains(response, "boom", status_code=502)


def _fake_translate(input_path, output_path, **kwargs):
    from engine import TranslationResult

    output_format = "pdf" if output_path.endswith(".pdf") else "docx"
    with open(output_path, "wb") as fh:
        fh.write(b"%PDF-1.4 translated" if output_format == "pdf" else b"PK translated")
    return TranslationResult(output_path, output_format, 1, 3)
