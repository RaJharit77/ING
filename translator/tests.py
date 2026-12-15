import io

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, TransactionTestCase, override_settings
from django.urls import reverse

try:
    from reportlab.pdfgen import canvas
except ImportError:  # pragma: no cover
    canvas = None

from .models import TranslationJob
from .services import _run_job
from .views import start_job


def make_pdf(text: str = "Goedemorgen, dit is een test.") -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf)
    c.drawString(72, 750, text)
    c.save()
    return buf.getvalue()


class FakeTranslator:
    def __init__(self, *args, **kwargs):
        pass

    def translate(self, text):
        return f"[FR] {text}"


class TranslationJobFormTests(TestCase):
    def test_rejects_non_pdf(self):
        data = {"source_lang": "nl", "target_lang": "fr", "title": ""}
        files = {"source_file": SimpleUploadedFile("a.txt", b"hello")}
        from .forms import TranslationJobForm

        form = TranslationJobForm(data, files)
        self.assertFalse(form.is_valid())
        self.assertIn("source_file", form.errors)

    def test_rejects_same_languages(self):
        data = {"source_lang": "fr", "target_lang": "fr", "title": ""}
        files = {"source_file": SimpleUploadedFile("a.pdf", make_pdf())}
        from .forms import TranslationJobForm

        form = TranslationJobForm(data, files)
        self.assertFalse(form.is_valid())
        self.assertIn("__all__", form.errors)

    def test_accepts_valid_pdf(self):
        data = {"source_lang": "nl", "target_lang": "fr", "title": "Test"}
        files = {"source_file": SimpleUploadedFile("a.pdf", make_pdf())}
        from .forms import TranslationJobForm

        form = TranslationJobForm(data, files)
        self.assertTrue(form.is_valid(), form.errors)


class HomeViewTests(TestCase):
    def test_get_shows_form(self):
        resp = self.client.get(reverse("home"))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Traduire")

    def test_post_creates_job_and_redirects(self):
        with override_settings():
            import unittest.mock as mock

            with mock.patch.object(
                __import__("translator.views", fromlist=["start_job"]),
                "start_job",
                return_value=None,
            ):
                resp = self.client.post(
                    reverse("home"),
                    {
                        "source_lang": "nl",
                        "target_lang": "fr",
                        "title": "Mon titre",
                        "source_file": SimpleUploadedFile("doc.pdf", make_pdf()),
                    },
                )
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(TranslationJob.objects.count(), 1)
        job = TranslationJob.objects.first()
        self.assertEqual(job.status, TranslationJob.Status.PENDING)
        self.assertEqual(job.original_filename, "doc.pdf")


class RunJobTests(TestCase):
    def test_run_job_translates_and_builds_pdf(self):
        import unittest.mock as mock

        job = TranslationJob.objects.create(
            source_file=SimpleUploadedFile("doc.pdf", make_pdf()),
            original_filename="doc.pdf",
            source_lang="nl",
            target_lang="fr",
            title="Titre",
        )
        with mock.patch(
            "translator.services.LibreTranslateClient", FakeTranslator
        ):
            _run_job(job.pk)

        job.refresh_from_db()
        self.assertEqual(job.status, TranslationJob.Status.DONE, job.error_message)
        self.assertGreaterEqual(job.page_count, 1)
        self.assertTrue(job.result_file)
        self.assertTrue(job.result_file.read().startswith(b"%PDF"))

    def test_run_job_error_sets_status(self):
        import unittest.mock as mock

        job = TranslationJob.objects.create(
            source_file=SimpleUploadedFile("bad.pdf", b"not a pdf at all"),
            original_filename="bad.pdf",
            source_lang="nl",
            target_lang="fr",
        )
        with mock.patch(
            "translator.services.LibreTranslateClient", FakeTranslator
        ):
            _run_job(job.pk)

        job.refresh_from_db()
        self.assertEqual(job.status, TranslationJob.Status.ERROR)
        self.assertTrue(job.error_message)


class JobDetailAndDownloadTests(TestCase):
    def _make_done_job(self):
        job = TranslationJob.objects.create(
            source_file=SimpleUploadedFile("doc.pdf", make_pdf()),
            original_filename="doc.pdf",
            source_lang="nl",
            target_lang="fr",
            status=TranslationJob.Status.DONE,
        )
        job.result_file.save(
            "doc_traduit.pdf", io.BytesIO(make_pdf("Bonjour")), save=True
        )
        return job

    def test_job_detail_done_shows_download(self):
        job = self._make_done_job()
        resp = self.client.get(reverse("job_detail", args=[job.pk]))
        self.assertContains(resp, "Télécharger le PDF traduit")

    def test_download_result(self):
        job = self._make_done_job()
        resp = self.client.get(reverse("download_result", args=[job.pk]))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp["Content-Type"], "application/pdf")

    def test_download_404_when_not_done(self):
        job = TranslationJob.objects.create(
            source_file=SimpleUploadedFile("doc.pdf", make_pdf()),
            original_filename="doc.pdf",
            source_lang="nl",
            target_lang="fr",
        )
        resp = self.client.get(reverse("download_result", args=[job.pk]))
        self.assertEqual(resp.status_code, 404)


class StartJobTests(TransactionTestCase):
    def test_start_job_runs_in_thread(self):
        import unittest.mock as mock

        job = TranslationJob.objects.create(
            source_file=SimpleUploadedFile("doc.pdf", make_pdf()),
            original_filename="doc.pdf",
            source_lang="nl",
            target_lang="fr",
        )
        with mock.patch(
            "translator.services.LibreTranslateClient", FakeTranslator
        ):
            thread = start_job(job)
        thread.join(timeout=30)
        job.refresh_from_db()
        self.assertEqual(job.status, TranslationJob.Status.DONE, job.error_message)
