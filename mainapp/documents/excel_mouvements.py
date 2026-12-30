import os
from io import BytesIO

from django.conf import settings
from django.utils import timezone
from openpyxl import Workbook
from openpyxl.drawing.image import Image as XLImage
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

from mainapp.documents.pdf_mouvements import ligne

LOGO_PATH = os.path.join(settings.BASE_DIR, "static", "mainapp", "logos", "logo_AFG_Bank.png")

LIGNE_ENTETES = 7


def inserer_logo(feuille, cellule="A1", hauteur=80):
    """Insère le logo en conservant ses proportions."""
    if not os.path.exists(LOGO_PATH):
        return
    logo = XLImage(LOGO_PATH)
    ratio = logo.width / logo.height
    logo.height = hauteur  # en pixels
    logo.width = int(hauteur * ratio)
    feuille.add_image(logo, cellule)


def construire_excel_mouvements(operations, debut, fin, sous_titre):
    """Retourne le fichier xlsx (bytes) des opérations pour la période donnée."""

    ENTETES = [
        "Date", "Libellé mouvement", "Nb titres échangés",
        "Initiateur de l'opération", "Banque", "Titres avant", "Titres après",
        "Bénéficiaire de l'opération", "Banque", "Titres avant", "Titres après",
    ]
    LARGEURS = [13, 32, 14, 34, 18, 12, 12, 34, 18, 12, 12]
    NOMBRES = (2, 5, 6, 9, 10)

    classeur = Workbook()
    feuille = classeur.active
    feuille.title = "Mouvements"

    centre = Alignment(horizontal="center", vertical="center")

    # Ligne 1 : lieu et date, à droite
    feuille["I1"] = f"Libreville, le {timezone.localdate():%d/%m/%Y}"
    feuille["I1"].alignment = Alignment(horizontal="right", vertical="top")
    feuille.merge_cells("I1:K1")

    # Lignes 2 et 3 : titre et banque, centrés
    feuille["A2"] = "HISTORIQUE DES MOUVEMENTS"
    feuille["A2"].font = Font(bold=True, size=14)
    feuille["A3"] = sous_titre
    feuille["A3"].font = Font(bold=True)
    for plage in ("A2:K2", "A3:K3"):
        feuille.merge_cells(plage)
        feuille[plage.split(":")[0]].alignment = centre

    for numero, hauteur in ((1, 20), (2, 24), (3, 20)):
        feuille.row_dimensions[numero].height = hauteur  # en points

    # Ligne 5 : période
    feuille["A5"] = "Période :"
    feuille["B5"] = f"du {debut:%d/%m/%Y} au {fin:%d/%m/%Y}"
    feuille["B5"].font = Font(bold=True)

    feuille.append([])  # ligne 6 vide
    feuille.append(ENTETES)  # ligne 7

    for op in operations:
        valeurs = ligne(op)
        valeurs[0] = op.date_ordre
        for i in NOMBRES:
            if valeurs[i].lstrip("-").isdecimal():
                valeurs[i] = int(valeurs[i])
        feuille.append(valeurs)
        for cellule in feuille[feuille.max_row]:
            if cellule.data_type == "f":  # un texte commençant par "=" reste du texte
                cellule.data_type = "s"
        feuille.cell(feuille.max_row, 1).number_format = "DD/MM/YYYY"

    trait = Side(style="thin")
    for rangee in feuille.iter_rows(min_row=LIGNE_ENTETES):
        for cellule in rangee:
            cellule.border = Border(left=trait, right=trait, top=trait, bottom=trait)
            cellule.alignment = Alignment(vertical="center", wrap_text=True)
    for cellule in feuille[LIGNE_ENTETES]:
        cellule.font = Font(bold=True)
        cellule.fill = PatternFill("solid", fgColor="D9D9D9")
    for i, largeur in enumerate(LARGEURS):
        feuille.column_dimensions[chr(ord("A") + i)].width = largeur

    inserer_logo(feuille)

    feuille.freeze_panes = f"A{LIGNE_ENTETES + 1}"
    feuille.auto_filter.ref = f"A{LIGNE_ENTETES}:K{feuille.max_row}"
    feuille.page_setup.orientation = "landscape"
    feuille.page_setup.fitToHeight = 0
    feuille.sheet_properties.pageSetUpPr.fitToPage = True
    feuille.print_title_rows = f"{LIGNE_ENTETES}:{LIGNE_ENTETES}"

    tampon = BytesIO()
    classeur.save(tampon)
    return tampon.getvalue()