import os
from datetime import datetime
from io import BytesIO

from django.conf import settings
from django.db.models import Count, Sum
from openpyxl import Workbook
from openpyxl.drawing.image import Image
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

from mainapp.models import Titre, Portefeuille

DOSSIER_LOGOS = os.path.join(settings.BASE_DIR, "static", "mainapp/logos")
LOGO_PATH = os.path.join(DOSSIER_LOGOS, "logo_AFG_Bank.png")
LOGO_PATH_SEEG = os.path.join(DOSSIER_LOGOS, "logo_SEEG.png")


def construire_excel_registre_central(public_id, buffer=None):
    titre = Titre.objects.get(public_id=public_id)
    logo_path = LOGO_PATH_SEEG if titre.old_id == 1 else LOGO_PATH

    lignes = list(
        Portefeuille.objects
        .filter(titre=titre, nb_titre__gt=0)
        .values("client__banque__libelle")
        .annotate(
            nb_actionnaires=Count("client", distinct=True),
            nombre_titres=Sum("nb_titre"),
        )
        .order_by("client__banque__libelle")
    )

    wb = Workbook()
    ws = wb.active
    ws.title = "Registre central"

    gras = Font(name="Arial", bold=True)
    normal = Font(name="Arial")
    centre = Alignment(horizontal="center", vertical="center", wrap_text=True)
    trait = Side(style="thin", color="000000")
    bordure = Border(left=trait, right=trait, top=trait, bottom=trait)
    gris = PatternFill("solid", fgColor="D9D9D9")

    for colonne, largeur in zip("ABCD", (38, 22, 22, 18)):
        ws.column_dimensions[colonne].width = largeur

    # En-tête
    ws.merge_cells("A1:C1")
    ws["A1"] = "REGISTRE CENTRAL DES ACTIONS PAR AFFILIES"
    ws["A1"].font = Font(name="Arial", bold=True, size=14)
    ws["A1"].alignment = centre
    ws.row_dimensions[1].height = 55

    if os.path.exists(logo_path):
        logo = Image(logo_path)
        logo.width, logo.height = 113, 68  # environ 3 cm x 1,8 cm
        ws.add_image(logo, "D1")

    ws.merge_cells("A3:D3")
    ws["A3"] = f"EN DATE DU :   {datetime.now():%d/%m/%Y %H:%M:%S}"
    ws["A3"].font = normal
    ws["A3"].alignment = centre

    ws.merge_cells("A4:D4")
    ws["A4"] = f"VALEUR :  {titre.libelle.upper()}"
    ws["A4"].font = gras

    # Tableau
    ligne_entete = 6
    premiere = ligne_entete + 1
    derniere = ligne_entete + len(lignes)
    ligne_total = derniere + 1

    ws.append([])  # ligne 5 vide
    ws.append(["Etablissement", "Nb d'actionnaires", "Nombre de titres", "Pourcentage"])

    for numero, ligne in enumerate(lignes, start=premiere):
        ws.append([
            ligne["client__banque__libelle"] or "",
            ligne["nb_actionnaires"],
            ligne["nombre_titres"] or 0,
            f"=IF($C${ligne_total}=0,0,C{numero}/$C${ligne_total})",
        ])

    if lignes:
        ws.append([
            "",
            f"=SUM(B{premiere}:B{derniere})",
            f"=SUM(C{premiere}:C{derniere})",
            "",
        ])
    else:
        ws.append(["", 0, 0, ""])

    for rangee in ws.iter_rows(min_row=ligne_entete, max_row=ligne_total, max_col=4):
        for cellule in rangee:
            cellule.border = bordure
            cellule.font = gras if cellule.row in (ligne_entete, ligne_total) else normal
            cellule.alignment = centre if cellule.column > 1 else Alignment(vertical="center")
            if cellule.row == ligne_entete:
                cellule.fill = gris
            elif cellule.column in (2, 3):
                cellule.number_format = "#,##0"
            elif cellule.column == 4:
                cellule.number_format = "0.00%"

    ws.page_setup.paperSize = ws.PAPERSIZE_A4
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.page_setup.fitToHeight = 0
    ws.print_title_rows = f"{ligne_entete}:{ligne_entete}"

    output = buffer if buffer is not None else BytesIO()
    wb.save(output)
    if buffer is None:
        output.seek(0)
    return output
