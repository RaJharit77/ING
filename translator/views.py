import os
import tempfile

from django.conf import settings
from django.http import FileResponse
from django.shortcuts import render
from django.views.decorators.http import require_http_methods

from engine import TranslationError, translate_file
from engine.languages import TARGET_LANGUAGE

from .forms import TranslationForm

OUTPUT_SUFFIXES = {".pdf": "_fr.pdf", ".docx": "_fr.docx"}


@require_http_methods(["GET", "POST"])
def home(request):
    if request.method == "POST":
        return _handle_translation(request)
    return render(request, "translator/home.html", {"form": TranslationForm()})


def _handle_translation(request):
    form = TranslationForm(request.POST, request.FILES)
    if not form.is_valid():
        return render(request, "translator/home.html", {"form": form}, status=400)

    upload = form.cleaned_data["document"]
    source = form.cleaned_data["source_lang"]

    with tempfile.TemporaryDirectory() as workdir:
        extension = os.path.splitext(upload.name)[1].lower()
        input_path = os.path.join(workdir, f"input{extension}")
        output_path = os.path.join(workdir, f"output{extension}")

        with open(input_path, "wb") as fh:
            for chunk in upload.chunks():
                fh.write(chunk)

        try:
            result = translate_file(
                input_path,
                output_path,
                source=source,
                translate_url=settings.TRANSLATE_URL,
                api_key=settings.TRANSLATE_API_KEY,
            )
        except (TranslationError, ValueError) as exc:
            form.add_error(None, str(exc))
            return render(request, "translator/home.html", {"form": form}, status=502)

        response = FileResponse(open(output_path, "rb"), content_type=_content_type(result.output_format))
        response["Content-Disposition"] = _attachment_name(upload.name, extension)
        return response


def _content_type(output_format: str) -> str:
    return "application/pdf" if output_format == "pdf" else (
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    )


def _attachment_name(original_name: str, extension: str) -> str:
    stem = os.path.splitext(original_name)[0]
    filename = f"{stem}{OUTPUT_SUFFIXES[extension]}"
    return f'attachment; filename="{filename}"'
