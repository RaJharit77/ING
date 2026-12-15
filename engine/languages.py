TARGET_LANGUAGE = "fr"
AUTO_DETECT = "auto"

LANGUAGES = {
    "en": "Anglais",
    "nl": "Néerlandais",
    "de": "Allemand",
    "es": "Espagnol",
    "it": "Italien",
    "pt": "Portugais",
    "ro": "Roumain",
    "pl": "Polonais",
    "ru": "Russe",
    "uk": "Ukrainien",
    "ar": "Arabe",
    "zh": "Chinois",
    "ja": "Japonais",
    "ko": "Coréen",
    "tr": "Turc",
    "hi": "Hindi",
    "sv": "Suédois",
    "da": "Danois",
    "fi": "Finnois",
    "cs": "Tchèque",
    "sk": "Slovaque",
    "el": "Grec",
    "hu": "Hongrois",
    "he": "Hébreu",
    "fa": "Persan",
    "id": "Indonésien",
    "vi": "Vietnamien",
}


def validate_language(code: str) -> bool:
    return code in (AUTO_DETECT, TARGET_LANGUAGE) or code in LANGUAGES
