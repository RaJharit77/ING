#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
translate_pdf.py
================

Traduit n'importe quel PDF vers une autre langue en utilisant LibreTranslate
(ou tout serveur compatible avec son API), puis reconstruit un PDF propre
qui respecte la structure logique du document d'origine :

  - paragraphes de texte traduits en paragraphes
  - tableaux détectés traduits cellule par cellule et reconstruits en tableaux
  - une page = une page (saut de page conservé)

Le PDF de sortie n'est PAS un clone pixel-perfect de l'original (positions
exactes, polices, images en arrière-plan ne sont pas reproduites). C'est un
document texte/tableaux propre, lisible, dans le style "rapport".

------------------------------------------------------------------------------
PRÉREQUIS
------------------------------------------------------------------------------
pip install pdfplumber reportlab requests --break-system-packages

Un serveur LibreTranslate accessible (gratuit en auto-hébergement, ou une
instance publique). Par défaut ce script pointe vers :
    https://libretranslate.com/translate
Si vous avez votre propre instance (recommandé pour de gros volumes, la
version publique limite fortement le débit / nécessite une clé API) :
    python translate_pdf.py input.pdf output.pdf --url http://localhost:5000/translate

------------------------------------------------------------------------------
UTILISATION
------------------------------------------------------------------------------
python translate_pdf.py input.pdf output.pdf --source nl --target fr

Arguments :
    input.pdf            Chemin du PDF source
    output.pdf            Chemin du PDF traduit à générer
    --source              Code langue source (ex: nl, en, de). "auto" pour détection auto.
    --target               Code langue cible (ex: fr, en, es)
    --url                  URL de l'endpoint /translate LibreTranslate
    --api-key              Clé API si votre instance LibreTranslate en exige une
    --title                Titre à afficher en haut du PDF traduit (optionnel)
    --no-tables            Désactive la détection de tableaux (tout traité comme texte)
    --dry-run              Extrait et affiche la structure détectée sans appeler l'API ni écrire de PDF

------------------------------------------------------------------------------
LIMITES CONNUES
------------------------------------------------------------------------------
- La mise en page (colonnes, positions exactes, images) n'est PAS préservée :
  le document est reconstruit en flux séquentiel (paragraphes + tableaux).
- LibreTranslate public est lent et rate-limité ; pour de gros documents,
  hébergez votre propre instance Docker :
      docker run -d -p 5000:5000 libretranslate/libretranslate
- La qualité de traduction de LibreTranslate est correcte mais inférieure à
  des services payants (DeepL, Google) sur du vocabulaire technique/juridique.
- Les PDF scannés (sans couche de texte) ne sont pas gérés ici (nécessitent
  un OCR préalable, voir /mnt/skills/public/pdf-reading/SKILL.md).
"""

import argparse
import sys
import time
import json
from dataclasses import dataclass, field
from typing import List, Union

import requests
import pdfplumber
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib import colors
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_LEFT


# ==============================================================================
# 1. STRUCTURES DE DONNÉES
# ==============================================================================

@dataclass
class TextBlock:
    """Un paragraphe de texte courant."""
    text: str
    page: int


@dataclass
class TableBlock:
    """Un tableau détecté, sous forme de liste de lignes (chaque ligne = liste de cellules)."""
    rows: List[List[str]]
    page: int


Block = Union[TextBlock, TableBlock]


@dataclass
class Document:
    blocks: List[Block] = field(default_factory=list)
    page_count: int = 0


# ==============================================================================
# 2. EXTRACTION DU PDF (texte + tableaux, dans l'ordre, page par page)
# ==============================================================================

def extract_document(pdf_path: str, detect_tables: bool = True) -> Document:
    """
    Parcourt le PDF page par page et construit une liste ordonnée de blocs
    (TextBlock / TableBlock). La détection de tableaux utilise les heuristiques
    de pdfplumber (lignes/quadrillage ou alignement de texte).
    """
    doc = Document()

    with pdfplumber.open(pdf_path) as pdf:
        doc.page_count = len(pdf.pages)

        for page_idx, page in enumerate(pdf.pages, start=1):
            tables_on_page = []
            table_bboxes = []

            if detect_tables:
                try:
                    found_tables = page.find_tables(
                        table_settings={
                            "vertical_strategy": "lines_strict",
                            "horizontal_strategy": "lines_strict",
                        }
                    )
                    if not found_tables:
                        # repli sur une heuristique plus permissive (texte aligné)
                        found_tables = page.find_tables(
                            table_settings={
                                "vertical_strategy": "text",
                                "horizontal_strategy": "text",
                            }
                        )
                except Exception:
                    found_tables = []

                for t in found_tables:
                    raw_rows = t.extract()
                    # Nettoyage : remplacer None par "", strip
                    clean_rows = [
                        [(c or "").strip() for c in row]
                        for row in raw_rows
                    ]
                    # Ignore les tableaux vides ou à une seule cellule (faux positifs)
                    non_empty_cells = sum(
                        1 for row in clean_rows for c in row if c
                    )
                    if non_empty_cells >= 2 and len(clean_rows) >= 1:
                        tables_on_page.append(clean_rows)
                        table_bboxes.append(t.bbox)

            # Extrait le texte de la page EN EXCLUANT les zones de tableaux,
            # pour ne pas dupliquer le contenu.
            if table_bboxes:
                page_for_text = page
                for bbox in table_bboxes:
                    page_for_text = page_for_text.outside_bbox(bbox)
                raw_text = page_for_text.extract_text() or ""
            else:
                raw_text = page.extract_text() or ""

            # Découpe le texte en paragraphes (séparés par ligne(s) vide(s)
            # ou simplement par ligne, pdfplumber ne rend pas toujours les
            # lignes vides ; on regroupe donc par blocs de lignes consécutives).
            paragraphs = _text_to_paragraphs(raw_text)

            for para in paragraphs:
                doc.blocks.append(TextBlock(text=para, page=page_idx))

            for rows in tables_on_page:
                doc.blocks.append(TableBlock(rows=rows, page=page_idx))

    return doc


def _text_to_paragraphs(raw_text: str) -> List[str]:
    """
    Regroupe les lignes brutes extraites en paragraphes. Heuristique simple :
    une nouvelle ligne qui commence par une majuscule après une ligne qui se
    termine par un point peut être un nouveau paragraphe, mais pour rester
    robuste et simple, on traite ici chaque ligne non vide comme un paragraphe
    indépendant (suffisant pour relevés, formulaires, factures). Pour du texte
    en prose continue, les lignes consécutives sont fusionnées.
    """
    if not raw_text.strip():
        return []

    lines = [l.strip() for l in raw_text.split("\n") if l.strip()]
    if not lines:
        return []

    paragraphs = []
    buffer = lines[0]

    for line in lines[1:]:
        # Heuristique de fusion : si la ligne précédente ne se termine pas
        # par une ponctuation forte ET que la ligne courante commence par
        # une minuscule, on considère qu'il s'agit de la suite de la même
        # phrase/paragraphe (cas du texte en prose justifié).
        ends_strong = buffer.rstrip().endswith((".", ":", ";", "!", "?"))
        starts_lower = line[:1].islower()

        if not ends_strong and starts_lower:
            buffer += " " + line
        else:
            paragraphs.append(buffer)
            buffer = line

    paragraphs.append(buffer)
    return paragraphs


# ==============================================================================
# 3. TRADUCTION VIA LIBRETRANSLATE
# ==============================================================================

class LibreTranslateClient:
    def __init__(self, url: str, source: str, target: str,
                 api_key: str = None, max_retries: int = 3,
                 chunk_size: int = 4000, pause_between_calls: float = 0.0):
        self.url = url
        self.source = source
        self.target = target
        self.api_key = api_key
        self.max_retries = max_retries
        self.chunk_size = chunk_size
        self.pause = pause_between_calls
        self._cache = {}

    def translate(self, text: str) -> str:
        """Traduit une chaîne, avec cache, découpage si trop longue, et retries."""
        if not text or not text.strip():
            return text

        if text in self._cache:
            return self._cache[text]

        if len(text) <= self.chunk_size:
            result = self._translate_single(text)
        else:
            # Découpe en morceaux sur des frontières de phrase si possible
            chunks = self._split_long_text(text, self.chunk_size)
            translated_chunks = [self._translate_single(c) for c in chunks]
            result = " ".join(translated_chunks)

        self._cache[text] = result
        return result

    def _translate_single(self, text: str) -> str:
        payload = {
            "q": text,
            "source": self.source,
            "target": self.target,
            "format": "text",
        }
        if self.api_key:
            payload["api_key"] = self.api_key

        last_error = None
        for attempt in range(1, self.max_retries + 1):
            try:
                resp = requests.post(self.url, data=payload, timeout=30)
                if resp.status_code == 200:
                    data = resp.json()
                    translated = data.get("translatedText", "")
                    if self.pause:
                        time.sleep(self.pause)
                    return translated if translated else text
                elif resp.status_code == 429:
                    # rate-limited : backoff progressif
                    wait = 2 ** attempt
                    print(f"  [!] Limite de débit atteinte, attente {wait}s...", file=sys.stderr)
                    time.sleep(wait)
                else:
                    last_error = f"HTTP {resp.status_code} : {resp.text[:200]}"
            except requests.RequestException as e:
                last_error = str(e)
                time.sleep(1.5 * attempt)

        print(f"  [!] Échec de traduction après {self.max_retries} tentatives "
              f"({last_error}). Texte original conservé.", file=sys.stderr)
        return text

    @staticmethod
    def _split_long_text(text: str, chunk_size: int) -> List[str]:
        """Découpe un texte long en morceaux <= chunk_size, de préférence sur des phrases."""
        sentences = text.replace("\n", " ").split(". ")
        chunks = []
        current = ""
        for sentence in sentences:
            candidate = (current + ". " + sentence) if current else sentence
            if len(candidate) > chunk_size and current:
                chunks.append(current.strip())
                current = sentence
            else:
                current = candidate
        if current:
            chunks.append(current.strip())
        return chunks if chunks else [text[i:i+chunk_size] for i in range(0, len(text), chunk_size)]


def translate_document(doc: Document, client: LibreTranslateClient, verbose: bool = True) -> Document:
    """Traduit chaque bloc du document (texte ou cellules de tableau) en place."""
    translated = Document(page_count=doc.page_count)
    total = len(doc.blocks)

    for i, block in enumerate(doc.blocks, start=1):
        if verbose:
            print(f"  Traduction bloc {i}/{total} (page {block.page})...", file=sys.stderr)

        if isinstance(block, TextBlock):
            new_text = client.translate(block.text)
            translated.blocks.append(TextBlock(text=new_text, page=block.page))

        elif isinstance(block, TableBlock):
            new_rows = []
            for row in block.rows:
                new_row = [client.translate(cell) if cell else cell for cell in row]
                new_rows.append(new_row)
            translated.blocks.append(TableBlock(rows=new_rows, page=block.page))

    return translated


# ==============================================================================
# 4. RECONSTRUCTION DU PDF (reportlab)
# ==============================================================================

def build_pdf(doc: Document, output_path: str, title: str = None):
    styles = getSampleStyleSheet()

    style_title = ParagraphStyle(
        "doc_title", parent=styles["Title"], fontSize=16, spaceAfter=10
    )
    style_para = ParagraphStyle(
        "doc_para", parent=styles["Normal"], fontSize=10, leading=14,
        spaceAfter=8, alignment=TA_LEFT
    )
    style_page_marker = ParagraphStyle(
        "page_marker", parent=styles["Normal"], fontSize=7.5,
        textColor=colors.HexColor("#999999"), spaceBefore=14, spaceAfter=4
    )
    style_table_cell = ParagraphStyle(
        "table_cell", parent=styles["Normal"], fontSize=8.5, leading=11
    )
    style_table_header = ParagraphStyle(
        "table_header", parent=styles["Normal"], fontSize=8.5, leading=11,
        textColor=colors.white, fontName="Helvetica-Bold"
    )

    pdf_doc = SimpleDocTemplate(
        output_path, pagesize=A4,
        leftMargin=18 * mm, rightMargin=18 * mm,
        topMargin=18 * mm, bottomMargin=18 * mm,
        title=title or "Document traduit",
    )

    story = []

    if title:
        story.append(Paragraph(_escape(title), style_title))
        story.append(Spacer(1, 4 * mm))

    current_page = None
    HEADER_RED = colors.HexColor("#444444")

    for block in doc.blocks:
        if block.page != current_page:
            current_page = block.page
            story.append(Paragraph(f"— Page {current_page} —", style_page_marker))

        if isinstance(block, TextBlock):
            if block.text.strip():
                story.append(Paragraph(_escape(block.text), style_para))

        elif isinstance(block, TableBlock):
            if not block.rows:
                continue

            # Construit la table reportlab avec retour à la ligne automatique
            # (chaque cellule devient un Paragraph pour permettre le wrap)
            n_cols = max(len(r) for r in block.rows)
            wrapped_rows = []
            for r_idx, row in enumerate(block.rows):
                padded = row + [""] * (n_cols - len(row))
                style = style_table_header if r_idx == 0 else style_table_cell
                wrapped_rows.append([Paragraph(_escape(c), style) for c in padded])

            available_width = pdf_doc.width
            col_width = available_width / n_cols

            tbl = Table(
                wrapped_rows,
                colWidths=[col_width] * n_cols,
                repeatRows=1 if len(wrapped_rows) > 1 else 0,
            )
            tbl.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), HEADER_RED),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cccccc")),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]))
            story.append(tbl)
            story.append(Spacer(1, 4 * mm))

    pdf_doc.build(story)


def _escape(text: str) -> str:
    """Échappe les caractères spéciaux XML pour reportlab Paragraph, et gère les sauts de ligne."""
    if text is None:
        return ""
    text = (
        text.replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
    )
    return text.replace("\n", "<br/>")


# ==============================================================================
# 5. POINT D'ENTRÉE / CLI
# ==============================================================================

def main():
    parser = argparse.ArgumentParser(
        description="Traduit un PDF avec LibreTranslate en conservant la structure (texte/tableaux)."
    )
    parser.add_argument("input_pdf", help="Chemin du PDF source")
    parser.add_argument("output_pdf", help="Chemin du PDF traduit à générer")
    parser.add_argument("--source", default="auto", help="Code langue source (ex: nl, en). 'auto' = détection.")
    parser.add_argument("--target", default="fr", help="Code langue cible (ex: fr)")
    parser.add_argument("--url", default="https://libretranslate.com/translate",
                         help="URL de l'endpoint LibreTranslate /translate")
    parser.add_argument("--api-key", default=None, help="Clé API LibreTranslate (si nécessaire)")
    parser.add_argument("--title", default=None, help="Titre à afficher en haut du PDF traduit")
    parser.add_argument("--no-tables", action="store_true", help="Désactive la détection de tableaux")
    parser.add_argument("--dry-run", action="store_true",
                         help="Affiche la structure extraite sans traduire ni écrire de PDF")
    args = parser.parse_args()

    print(f"[1/3] Extraction du contenu de '{args.input_pdf}'...", file=sys.stderr)
    doc = extract_document(args.input_pdf, detect_tables=not args.no_tables)
    n_text = sum(1 for b in doc.blocks if isinstance(b, TextBlock))
    n_tables = sum(1 for b in doc.blocks if isinstance(b, TableBlock))
    print(f"      {doc.page_count} page(s), {n_text} bloc(s) de texte, {n_tables} tableau(x) détecté(s).",
          file=sys.stderr)

    if args.dry_run:
        for i, block in enumerate(doc.blocks):
            if isinstance(block, TextBlock):
                preview = block.text[:80].replace("\n", " ")
                print(f"[p{block.page}] TEXTE  : {preview}")
            else:
                print(f"[p{block.page}] TABLEAU: {len(block.rows)} ligne(s) x "
                      f"{max(len(r) for r in block.rows)} colonne(s) -> {block.rows[0]}")
        return

    print(f"[2/3] Traduction {args.source} -> {args.target} via {args.url} ...", file=sys.stderr)
    client = LibreTranslateClient(
        url=args.url, source=args.source, target=args.target, api_key=args.api_key
    )
    translated_doc = translate_document(doc, client)

    print(f"[3/3] Génération du PDF '{args.output_pdf}'...", file=sys.stderr)
    build_pdf(translated_doc, args.output_pdf, title=args.title)

    print("Terminé.", file=sys.stderr)


if __name__ == "__main__":
    main()
