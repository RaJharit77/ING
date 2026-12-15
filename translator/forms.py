from django import forms
from django.conf import settings

from .models import TranslationJob

LANGUAGES = [
    ("auto", "Détection automatique"),
    ("nl", "Néerlandais"),
    ("fr", "Français"),
    ("en", "Anglais"),
    ("de", "Allemand"),
    ("es", "Espagnol"),
    ("it", "Italien"),
    ("pt", "Portugais"),
]


class TranslationJobForm(forms.ModelForm):
    source_lang = forms.ChoiceField(choices=LANGUAGES, initial="auto", label="Langue source")
    target_lang = forms.ChoiceField(
        choices=[l for l in LANGUAGES if l[0] != "auto"],
        initial="fr",
        label="Langue cible",
    )
    title = forms.CharField(
        max_length=255,
        required=False,
        label="Titre du document traduit (optionnel)",
    )

    class Meta:
        model = TranslationJob
        fields = ["source_file"]
        labels = {"source_file": "Fichier PDF à traduire"}
        widgets = {
            "source_file": forms.ClearableFileInput(attrs={"accept": ".pdf,application/pdf"})
        }

    def clean_source_file(self):
        f = self.cleaned_data["source_file"]
        if f.size > settings.MAX_UPLOAD_SIZE:
            raise forms.ValidationError(
                f"Fichier trop volumineux (max {settings.MAX_UPLOAD_SIZE // (1024 * 1024)} Mo)."
            )
        if not f.name.lower().endswith(".pdf"):
            raise forms.ValidationError("Seuls les fichiers PDF sont acceptés.")
        return f

    def clean(self):
        cleaned = super().clean()
        if cleaned.get("source_lang") == cleaned.get("target_lang") != "auto":
            raise forms.ValidationError(
                "La langue source et la langue cible doivent être différentes."
            )
        return cleaned
