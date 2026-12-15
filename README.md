# TranslatING

Traduisez vos documents **PDF** et **DOCX** vers le **français**, depuis toutes les langues étrangères importantes.

- **Application web** (Django) déployable sur Vercel : envoyez un document, téléchargez la traduction.
- **CLI** intégré pour une utilisation en ligne de commande.
- **Moteur** indépendant du framework (`engine/`) : extraction (pdfplumber / python-docx), traduction (LibreTranslate), rendu (reportlab).

## Langues prises en charge

Détection automatique de la langue source, ou parmi 27 langues :
anglais, néerlandais, allemand, espagnol, italien, portugais, roumain, polonais, russe, ukrainien, arabe, chinois, japonais, coréen, turc, hindi, suédois, danois, finnois, tchèque, slovaque, grec, hongrois, hébreu, persan, indonésien, vietnamien.

La liste complète est affichée avec `python -m engine --list-languages`.

## Installation

```bash
pip install -r requirements.txt
python manage.py runserver
```

Ouvrez http://127.0.0.1:8000/, envoyez un PDF ou DOCX, choisissez la langue source (ou détection automatique) et téléchargez le document traduit.

## CLI

```bash
python -m engine input.pdf                        # -> input_traduit.pdf
python -m engine input.docx -o note_fr.docx --source nl
python -m engine rapport.pdf --title "Rapport" --no-tables
python -m engine --list-languages
```

Options principales :

| Option | Description |
| --- | --- |
| `--source` | Langue source (`auto` par défaut) |
| `--target` | Langue cible (`fr` par défaut) |
| `--url` | Endpoint LibreTranslate (défaut : `$TRANSLATE_URL` ou libretranslate.com) |
| `--api-key` | Clé API LibreTranslate (défaut : `$TRANSLATE_API_KEY`) |
| `--title` | Titre affiché en haut du PDF traduit |
| `--no-tables` | Désactive la détection de tableaux (PDF) |

## Déploiement sur Vercel

Le dépôt contient `vercel.json` prêt à l'emploi (entrypoint WSGI, runtime Python 3.12, durée maximale 60 s).

1. Poussez le dépôt sur GitHub.
2. Sur [vercel.com](https://vercel.com), importez le dépôt : le framework est détecté automatiquement, rien à configurer.
3. (Recommandé) Définissez les variables d'environnement :

| Variable | Rôle |
| --- | --- |
| `DJANGO_SECRET_KEY` | Clé secrète Django (obligatoire en production) |
| `TRANSLATE_URL` | Endpoint LibreTranslate — utilisez votre propre instance pour de gros volumes : `docker run -d -p 5000:5000 libretranslate/libretranslate` |
| `TRANSLATE_API_KEY` | Clé API de l'instance (si nécessaire) |
| `DJANGO_ALLOWED_HOSTS` | Domaines autorisés (défaut : `*`) |

Notes serverless : la traduction est synchrone (upload → traitement → téléchargement direct), sans base de données ni état persistant. Les très gros documents peuvent dépasser le délai de la fonction Vercel ; dans ce cas, utilisez le CLI en local.

## Tests

```bash
python manage.py test
```

## Structure

```
engine/       Moteur de traduction (langues, extraction, traduction, rendu, pipeline, CLI)
translator/   Application web Django (formulaire, vue de téléchargement)
ing_project/  Configuration Django (settings, WSGI)
vercel.json   Configuration de déploiement Vercel
docs/pdf/     Documents d'exemple
```
