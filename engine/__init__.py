"""TranslatING: moteur de traduction de documents PDF et DOCX."""

from .languages import AUTO_DETECT, LANGUAGES, TARGET_LANGUAGE, validate_language
from .pipeline import SUPPORTED_EXTENSIONS, TranslationResult, translate_file
from .translation import LibreTranslate, NullTranslator, TranslationError, Translator

__all__ = [
    "AUTO_DETECT",
    "LANGUAGES",
    "SUPPORTED_EXTENSIONS",
    "TARGET_LANGUAGE",
    "LibreTranslate",
    "NullTranslator",
    "TranslationError",
    "TranslationResult",
    "Translator",
    "translate_file",
    "validate_language",
]
