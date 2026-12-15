from django.contrib import admin

from .models import TranslationJob


@admin.register(TranslationJob)
class TranslationJobAdmin(admin.ModelAdmin):
    list_display = (
        "original_filename",
        "source_lang",
        "target_lang",
        "status",
        "page_count",
        "block_count",
        "created_at",
    )
    list_filter = ("status", "source_lang", "target_lang")
    readonly_fields = (
        "original_filename",
        "result_file",
        "status",
        "error_message",
        "page_count",
        "block_count",
        "created_at",
        "updated_at",
    )
