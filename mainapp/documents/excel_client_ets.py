import os
from io import BytesIO

from django.conf import settings
from django.utils import timezone
from openpyxl import Workbook
from openpyxl.cell.rich_text import CellRichText, TextBlock
from openpyxl.cell.text import InlineFont
from openpyxl.drawing.image import Image as XLImage
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

from mainapp.models import Etablissement, Portefeuille, Titre

LOGO_PATH = os.path.join(settings.BASE_DIR, "static", "mainapp", "logos", "logo_AFG_Bank.png")


def ajouter_logo(ws, cellule="E1", largeur=100):
    if not os.path.exists(LOGO_PATH):
        return
    logo = XLImage(LOGO_PATH)
    ratio = logo.height / logo.width
    logo.width = largeur  # en pixels
    logo.height = int(largeur * ratio)
    ws.row_dimensions[1].height = max(60, logo.height * 0.75 + 6)  # en points
    ws.add_image(logo, cellule)


def exp_clients_etablissements(titre_id, ets_id):
    ENTETES = ["ORDRE", "QUALITE", "NOMS OU RAISON SOCIALE", "PRENOMS", "NB ACTIONS"]
    LARGEURS = [10, 14, 40, 30, 14]
    LIGNE_ENTETE = 6

    titre = Titre.objects.get(public_id=titre_id)
    ets = Etablissement.objects.get(public_id=ets_id)

    portefeuilles = (
        Portefeuille.objects.filter(titre=titre, etablissement=ets, nb_titre__gt=0)
        .values("client__nom_client", "client__prenom_client",
                "client__qualite__libelle", "nb_titre")
        .order_by("client__nom_client", "client__prenom_client")
    )

    wb = Workbook()
    ws = wb.active
    ws.title = "Actionnaires"

    # En-tête du document : titre, date et valeur centrés
    lignes = {
        2: f"LISTE DES ACTIONNAIRES {titre.libelle} - {ets.libelle}",
        3: f"EN DATE DU :   {timezone.localtime():%d/%m/%Y %H:%M:%S}",
        4: CellRichText("VALEUR :  ", TextBlock(InlineFont(b=True), titre.libelle)),
    }
    for numero, valeur in lignes.items():
        ws.merge_cells(f"A{numero}:E{numero}")
        c = ws.cell(row=numero, column=1, value=valeur)
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    ws["A2"].font = Font(bold=True, size=14)
    ws.row_dimensions[2].height = 36

    # En-têtes du tableau
    thin = Side(style="thin", color="000000")
    bordure = Border(left=thin, right=thin, top=thin, bottom=thin)

    for col, (texte, largeur) in enumerate(zip(ENTETES, LARGEURS), start=1):
        c = ws.cell(row=LIGNE_ENTETE, column=col, value=texte)
        c.font = Font(bold=True)
        c.fill = PatternFill("solid", fgColor="F2F2F2")
        c.alignment = Alignment(horizontal="center", vertical="center")
        c.border = bordure
        ws.column_dimensions[c.column_letter].width = largeur

    # Données
    for ordre, p in enumerate(portefeuilles.iterator(chunk_size=2000), start=1):
        valeurs = [
            ordre,
            p["client__qualite__libelle"] or "",
            p["client__nom_client"] or "",
            p["client__prenom_client"] or "",
            p["nb_titre"],
        ]
        for col, valeur in enumerate(valeurs, start=1):
            c = ws.cell(row=LIGNE_ENTETE + ordre, column=col, value=valeur)
            c.border = bordure
            if c.data_type == "f":  # un texte commençant par "=" reste du texte
                c.data_type = "s"

    ajouter_logo(ws)

    ws.freeze_panes = f"A{LIGNE_ENTETE + 1}"
    ws.print_title_rows = f"{LIGNE_ENTETE}:{LIGNE_ENTETE}"
    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToHeight = 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True

    buffer = BytesIO()
    wb.save(buffer)
    return buffer.getvalue()