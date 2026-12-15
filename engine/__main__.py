import argparse
import os
import sys

from .languages import AUTO_DETECT, LANGUAGES, validate_language
from .pipeline import SUPPORTED_EXTENSIONS, translate_file


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="engine",
        description="Traduit un PDF ou un DOCX vers une autre langue (français par défaut).",
    )
    parser.add_argument("input", nargs="?", help="Fichier source (.pdf ou .docx)")
    parser.add_argument("output", nargs="?", help="Fichier traduit (par défaut: <input>_traduit.<ext>)")
    parser.add_argument("--source", default=AUTO_DETECT, help="Code langue source (auto par défaut)")
    parser.add_argument("--target", default="fr", help="Code langue cible (fr par défaut)")
    parser.add_argument("--url", default=None, help="URL de l'endpoint LibreTranslate (défaut: $TRANSLATE_URL)")
    parser.add_argument("--api-key", default=None, help="Clé API LibreTranslate (défaut: $TRANSLATE_API_KEY)")
    parser.add_argument("--title", default=None, help="Titre affiché en haut du PDF traduit")
    parser.add_argument("--no-tables", action="store_true", help="Désactive la détection de tableaux (PDF)")
    parser.add_argument("--list-languages", action="store_true", help="Affiche les langues disponibles")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    if args.list_languages:
        _print_languages()
        return 0

    try:
        _check_args(args)
    except ValueError as exc:
        print(f"Erreur: {exc}", file=sys.stderr)
        return 1
    output = args.output or _default_output(args.input)
    print(f"Traduction de {args.input} ({args.source} -> {args.target})...")
    result = translate_file(
        args.input,
        output,
        source=args.source,
        detect_tables=not args.no_tables,
        title=args.title,
        translate_url=args.url,
        api_key=args.api_key,
    )
    print(f"Terminé: {result.output_path} ({result.block_count} bloc(s) traduit(s))")
    return 0


def _check_args(args) -> None:
    if not args.input:
        raise ValueError("Fichier source manquant (voir --help)")
    if not os.path.isfile(args.input):
        raise ValueError(f"Fichier introuvable: {args.input}")
    extension = os.path.splitext(args.input)[1].lower()
    if extension not in SUPPORTED_EXTENSIONS:
        raise ValueError(f"Format non supporté: {extension}. Formats acceptés: PDF, DOCX")
    if not validate_language(args.source):
        raise ValueError(f"Langue source inconnue: {args.source}")
    if not validate_language(args.target):
        raise ValueError(f"Langue cible inconnue: {args.target}")
    if args.source == args.target:
        raise ValueError("Les langues source et cible doivent être différentes")


def _default_output(input_path: str) -> str:
    stem, extension = os.path.splitext(input_path)
    return f"{stem}_traduit{extension}"


def _print_languages() -> None:
    print("auto : Détection automatique")
    for code, name in sorted(LANGUAGES.items(), key=lambda item: item[1]):
        print(f"{code:4} : {name}")


if __name__ == "__main__":
    sys.exit(main())
