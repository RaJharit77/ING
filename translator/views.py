from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render

from .forms import TranslationJobForm
from .models import TranslationJob
from .services import start_job


def home(request):
    if request.method == "POST":
        form = TranslationJobForm(request.POST, request.FILES)
        if form.is_valid():
            job = form.save(commit=False)
            job.original_filename = request.FILES["source_file"].name
            job.save()
            start_job(job)
            return redirect("job_detail", pk=job.pk)
    else:
        form = TranslationJobForm()
    jobs = TranslationJob.objects.all()[:20]
    return render(request, "translator/home.html", {"form": form, "jobs": jobs})


def job_detail(request, pk):
    job = get_object_or_404(TranslationJob, pk=pk)
    return render(request, "translator/job_detail.html", {"job": job})


def download_result(request, pk):
    job = get_object_or_404(TranslationJob, pk=pk)
    if not job.result_file:
        raise Http404("Le PDF traduit n'est pas encore disponible.")
    response = FileResponse(job.result_file.open("rb"), content_type="application/pdf")
    response["Content-Disposition"] = f'attachment; filename="{job.original_filename}"'
    return response
