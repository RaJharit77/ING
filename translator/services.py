import threading

from django.conf import settings
from django.db import close_old_connections

from translate_pdf import (
    LibreTranslateClient,
    TableBlock,
    TextBlock,
    build_pdf,
    extract_document,
    translate_document,
)
from .models import TranslationJob


def _run_job(job_id: int):
    from .models import TranslationJob

    job = TranslationJob.objects.get(pk=job_id)
    close_old_connections()
    try:
        job.status = TranslationJob.Status.PROCESSING
        job.save(update_fields=["status", "updated_at"])

        doc = extract_document(job.source_file.path, detect_tables=True)
        n_text = sum(1 for b in doc.blocks if isinstance(b, TextBlock))
        n_tables = sum(1 for b in doc.blocks if isinstance(b, TableBlock))
        job.page_count = doc.page_count
        job.block_count = n_text + n_tables

        client = LibreTranslateClient(
            url=settings.TRANSLATE_URL,
            source=job.source_lang,
            target=job.target_lang,
            api_key=settings.TRANSLATE_API_KEY,
        )
        translated = translate_document(doc, client, verbose=False)

        output_name = (
            job.source_file.path.rsplit(".pdf", 1)[0] + "_traduit.pdf"
        )
        build_pdf(translated, output_name, title=job.title or None)

        with open(output_name, "rb") as fh:
            job.result_file.save(
                output_name.rsplit("/", 1)[-1], fh, save=False
            )
        job.status = TranslationJob.Status.DONE
        job.save()
    except Exception as exc:
        job.status = TranslationJob.Status.ERROR
        job.error_message = str(exc)
        job.save(update_fields=["status", "error_message", "updated_at"])
    finally:
        close_old_connections()
        if "output_name" in locals():
            import os

            try:
                os.remove(output_name)
            except OSError:
                pass


def start_job(job: TranslationJob):
    thread = threading.Thread(target=_run_job, args=(job.pk,), daemon=True)
    thread.start()
    return thread
