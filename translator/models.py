from django.db import models


class TranslationJob(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "En attente"
        PROCESSING = "processing", "En cours"
        DONE = "done", "Terminé"
        ERROR = "error", "Erreur"

    source_file = models.FileField(upload_to="uploads/")
    result_file = models.FileField(upload_to="results/", null=True, blank=True)
    original_filename = models.CharField(max_length=255)
    source_lang = models.CharField(max_length=8, default="auto")
    target_lang = models.CharField(max_length=8, default="fr")
    title = models.CharField(max_length=255, blank=True)
    status = models.CharField(
        max_length=16, choices=Status.choices, default=Status.PENDING
    )
    error_message = models.TextField(blank=True)
    page_count = models.PositiveIntegerField(null=True, blank=True)
    block_count = models.PositiveIntegerField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.original_filename} ({self.source_lang} -> {self.target_lang}, {self.status})"
