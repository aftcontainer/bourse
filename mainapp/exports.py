import os
from io import BytesIO
import openpyxl
from django.conf import settings

from openpyxl.styles import Font, Alignment, PatternFill, Side, Border
from openpyxl.drawing.image import Image as XLImage

from mainapp.models import Titre, Portefeuille, Etablissement

TEMPLATE = os.path.join(settings.BASE_DIR, "core", "exports", "clients_titre.xlsx")
PREMIERE_LIGNE = 4
LIGNE_ENTETE = 3



DOSSIER_LOGOS = os.path.join(settings.BASE_DIR, "static", "mainapp", "logos")
LOGO_PATH = os.path.join(DOSSIER_LOGOS, "logo_AFG_Bank.png")


def ajouter_logo(ws, cellule="E1", largeur=100):
    """Insère le logo dans la feuille, en conservant ses proportions."""
    if not os.path.exists(LOGO_PATH):
        return

    logo = XLImage(LOGO_PATH)
    ratio = logo.height / logo.width
    logo.width = largeur  # en pixels
    logo.height = int(largeur * ratio)

    # La hauteur de ligne est en points (1 px = 0,75 pt)
    ws.row_dimensions[1].height = max(60, logo.height * 0.75 + 6)
    ws.add_image(logo, cellule)


def exp_clients_titre(public_id):
    ENTETES = ["ORDRE", "QUALITE", "NOMS OU RAISON SOCIALE", "PRENOMS", "NB ACTIONS"]
    LARGEURS = [10, 14, 40, 30, 14]

    titre = Titre.objects.get(public_id=public_id)

    portefeuilles = (
        Portefeuille.objects.filter(titre=titre, nb_titre__gt=0)
        .values("client__nom_client", "client__prenom_client",
                "client__qualite__libelle", "nb_titre")
        .order_by("client__nom_client", "client__prenom_client")
    )

    wb = openpyxl.load_workbook(TEMPLATE)
    ws = wb.active

    # Titre du document
    if "A1:F1" not in {str(r) for r in ws.merged_cells.ranges}:
        ws.merge_cells("A1:F1")
    cell = ws["A1"]
    cell.value = f"LISTE ACTIONNAIRES - {titre.libelle}"
    cell.font = Font(bold=True, size=14)
    cell.alignment = Alignment(horizontal="center", vertical="center")

    # En-têtes du tableau
    thin = Side(style="thin", color="000000")
    bordure = Border(left=thin, right=thin, top=thin, bottom=thin)

    for col, (texte, largeur) in enumerate(zip(ENTETES, LARGEURS), start=1):
        c = ws.cell(row=LIGNE_ENTETE, column=col, value=texte)
        c.font = Font(bold=True, color="000000")
        c.fill = PatternFill("solid", fgColor="F2F2F2")
        c.alignment = Alignment(horizontal="center", vertical="center")
        c.border = bordure
        ws.column_dimensions[c.column_letter].width = largeur

    # Données
    row = PREMIERE_LIGNE
    for ordre, p in enumerate(portefeuilles.iterator(chunk_size=2000), start=1):
        ws.cell(row=row, column=1, value=ordre)
        ws.cell(row=row, column=2, value=p["client__qualite__libelle"] or "")
        ws.cell(row=row, column=3, value=p["client__nom_client"] or "")
        ws.cell(row=row, column=4, value=p["client__prenom_client"] or "")
        ws.cell(row=row, column=5, value=p["nb_titre"])
        row += 1

    # Supprime les lignes d'exemple restantes du modèle
    if ws.max_row >= row:
        ws.delete_rows(row, ws.max_row - row + 1)

    # Logo
    ajouter_logo(ws)

    buffer = BytesIO()
    wb.save(buffer)
    return buffer.getvalue()



