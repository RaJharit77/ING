import os
import time
import subprocess
from pdf2docx import Converter
from docx import Document
from deep_translator import GoogleTranslator

def convert_docx_to_pdf(docx_path, pdf_path):
    """
    Convertit un fichier DOCX en PDF en utilisant LibreOffice en ligne de commande.
    Si LibreOffice n'est pas disponible, affiche un avertissement et ne fait rien.
    """
    try:
        # Vérifier si soffice est accessible
        subprocess.run(['soffice', '--version'], check=True, capture_output=True)
        print("   Conversion du DOCX en PDF via LibreOffice...")
        # --headless : pas d'interface graphique
        # --convert-to pdf : format de sortie
        # --outdir : répertoire de sortie (on extrait le chemin)
        out_dir = os.path.dirname(os.path.abspath(pdf_path))
        cmd = [
            'soffice', '--headless', '--convert-to', 'pdf',
            docx_path, '--outdir', out_dir
        ]
        subprocess.run(cmd, check=True)
        print(f"   PDF généré : {pdf_path}")
        return True
    except (subprocess.CalledProcessError, FileNotFoundError):
        print("   ⚠️ LibreOffice (soffice) n'est pas installé ou inaccessible.")
        print("   Le fichier DOCX traduit a été sauvegardé, mais pas de PDF.")
        print("   Installez LibreOffice pour activer la conversion PDF.")
        return False

def translate_pdf_preserve_structure(pdf_path, output_pdf_path, source_lang='nl', target_lang='fr'):
    temp_docx = "temp_conversion.docx"
    translated_docx = "translated_temp.docx"  # DOCX intermédiaire traduit

    print("1. Conversion du PDF en DOCX (Cela peut prendre 1 à 2 minutes pour 50 pages)...")
    try:
        cv = Converter(pdf_path)
        cv.convert(temp_docx)
        cv.close()
    except Exception as e:
        print(f"Erreur lors de la conversion : {e}")
        return

    print("2. Initialisation du traducteur...")
    translator = GoogleTranslator(source=source_lang, target=target_lang)
    doc = Document(temp_docx)

    print("3. Traduction en cours (Avec pauses pour éviter le blocage Google)...")
    
    def translate_paragraph(paragraph):
        original_text = paragraph.text.strip()
        # Ignorer les textes vides ou composés uniquement de chiffres, dates, montants
        if original_text and len(original_text) > 2 and not original_text.replace('-', '').replace(',', '').replace('.', '').replace(' ', '').isnumeric():
            try:
                paragraph.text = translator.translate(original_text)
                print(f" ✓ Traduit : {original_text[:30]}...")
                time.sleep(0.5)  # Pause pour respecter les limites de Google
            except Exception as e:
                print(f" ✗ Échec sur : {original_text[:30]}... (Raison: {e})")

    print(" -> Traduction du texte principal...")
    for p in doc.paragraphs:
        translate_paragraph(p)

    print(" -> Traduction des tableaux...")
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                for p in cell.paragraphs:
                    translate_paragraph(p)

    print("4. Sauvegarde du DOCX traduit...")
    doc.save(translated_docx)
    
    # Nettoyer le DOCX temporaire de la conversion initiale
    if os.path.exists(temp_docx):
        os.remove(temp_docx)

    print("5. Conversion du DOCX traduit en PDF...")
    success = convert_docx_to_pdf(translated_docx, output_pdf_path)

    if success:
        # Supprimer le DOCX intermédiaire (facultatif)
        if os.path.exists(translated_docx):
            os.remove(translated_docx)
        print(f"Terminé ! Le fichier PDF traduit se trouve ici : {output_pdf_path}")
    else:
        print(f"Le DOCX traduit a été sauvegardé sous : {translated_docx}")

if __name__ == "__main__":
    fichier_source = "ing_nl_92_compressed.pdf" 
    fichier_traduit_pdf = "ing_nl_92_compressed_traduit.pdf"
    
    translate_pdf_preserve_structure(fichier_source, fichier_traduit_pdf, source_lang='nl', target_lang='fr')
