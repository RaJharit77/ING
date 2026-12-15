from django import forms

from engine.languages import AUTO_DETECT, LANGUAGES

SOURCE_CHOICES = [("auto", "Détection automatique")] + sorted(
    LANGUAGES.items(), key=lambda item: item[1]
)

SOURCE_CODES = {AUTO_DETECT, *LANGUAGES}


class TranslationForm(forms.Form):
    document = forms.FileField(
        label="Document à traduire",
        widget=forms.ClearableFileInput(attrs={"accept": ".pdf,.docx"}),
    )
    source_lang = forms.ChoiceField(choices=SOURCE_CHOICES, initial=AUTO_DETECT, label="Langue source")

    def clean_document(self):
        document = self.cleaned_data["document"]
        if not document.name.lower().endswith((".pdf", ".docx")):
            raise forms.ValidationError("Seuls les fichiers PDF et DOCX sont acceptés.")
        return document

    def clean_source_lang(self):
        code = self.cleaned_data["source_lang"]
        if code not in SOURCE_CODES:
            raise forms.ValidationError("Langue source inconnue.")
        return code
