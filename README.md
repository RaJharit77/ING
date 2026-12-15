# TranslatING

Traduction de documents PDF (néerlandais → français par défaut) via une application web Django.

## Contenu

- `translate_pdf.py` : pipeline CLI d'extraction (pdfplumber), traduction (LibreTranslate) et reconstruction du PDF (reportlab).
- `script.py` : variante CLI via pdf2docx + Google Translate (nécessite LibreOffice).
- `translator/` : application Django qui expose le pipeline `translate_pdf.py` via une interface web.

## Application web Django

### Installation

```bash
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```

Puis ouvrez http://127.0.0.1:8000/.

### Utilisation

1. Envoyez un PDF, choisissez la langue source (ou détection automatique) et la langue cible.
2. La traduction tourne en tâche de fond ; la page du travail s'actualise automatiquement.
3. Une fois le travail terminé, téléchargez le PDF traduit.

L'endpoint LibreTranslate et la clé API se configurent dans `ing_project/settings.py`
(`TRANSLATE_URL`, `TRANSLATE_API_KEY`). Pour de gros volumes, hébergez votre propre instance :

```bash
docker run -d -p 5000:5000 libretranslate/libretranslate
```

et pointez `TRANSLATE_URL` vers `http://localhost:5000/translate`.

Un back-office d'administration des travaux est disponible sur `/admin/`
(`python manage.py createsuperuser` pour créer un compte).

## CLI (sans interface web)

```bash
python translate_pdf.py input.pdf output.pdf --source nl --target fr
python script.py  # variante pdf2docx + Google Translate
```

## Tests

```bash
python manage.py test
```
