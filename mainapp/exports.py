import os
from io import BytesIO
import openpyxl
from django.conf import settings

from openpyxl.styles import Font, Alignment, PatternFill, Side, Border
from mainapp.models import Titre, Portefeuille, Etablissement

TEMPLATE = os.path.join(settings.BASE_DIR, "core", "exports", "clients_titre.xlsx")
PREMIERE_LIGNE = 4
LIGNE_ENTETE = 3



def exp_clients_titre(public_id):
    ENTETES = ["ORDRE", "QUALITE", "NOMS OU RAISON SOCIALE", "PRENOMS", "NB ACTIONS"]
    LARGEURS = [10, 14, 40, 30, 14]

    titre = Titre.objects.get(public_id=public_id)

    qs = Portefeuille.objects.filter(titre=titre, nb_titre__gt=0)
    portefeuilles = (
        qs.values("client__nom_client", "client__prenom_client",
                  "client__qualite__libelle", "nb_titre")
        .order_by("client__nom_client", "client__prenom_client")
    )

    wb = openpyxl.load_workbook(TEMPLATE)
    ws = wb.active

    if "A1:F1" not in {str(r) for r in ws.merged_cells.ranges}:
        ws.merge_cells("A1:F1")
    cell = ws["A1"]
    cell.value = f"LISTE ACTIONNAIRES - {titre.libelle}"
    cell.font = Font(bold=True, size=14)
    cell.alignment = Alignment(horizontal="center", vertical="center")

    row = PREMIERE_LIGNE

    thin = Side(style="thin", color="000000")
    bordure = Border(left=thin, right=thin, top=thin, bottom=thin)

    for col, (texte, largeur) in enumerate(zip(ENTETES, LARGEURS), start=1):
        c = ws.cell(row=LIGNE_ENTETE, column=col, value=texte)
        c.font = Font(bold=True, color="000000")  # couleur explicite : évite le texte blanc sur blanc
        c.fill = PatternFill("solid", fgColor="F2F2F2")
        c.alignment = Alignment(horizontal="center", vertical="center")
        c.border = bordure
        ws.column_dimensions[c.column_letter].width = largeur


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

    buffer = BytesIO()
    wb.save(buffer)
    return buffer.getvalue()

def exp_clients_etablissements(titre_id,ets_id):
    ENTETES = ["ORDRE", "QUALITE", "NOMS OU RAISON SOCIALE", "PRENOMS", "NB ACTIONS"]
    LARGEURS = [10, 14, 40, 30, 14]

    titre = Titre.objects.get(public_id=titre_id)
    ets = Etablissement.objects.get(public_id=ets_id)

    qs = Portefeuille.objects.filter(titre=titre,etablissement=ets, nb_titre__gt=0)
    portefeuilles = (
        qs.values("client__nom_client", "client__prenom_client",
                  "client__qualite__libelle", "nb_titre")
        .order_by("client__nom_client", "client__prenom_client")
    )

    wb = openpyxl.load_workbook(TEMPLATE)
    ws = wb.active

    if "A1:F1" not in {str(r) for r in ws.merged_cells.ranges}:
        ws.merge_cells("A1:F1")
    cell = ws["A1"]
    cell.value = f"LISTE ACTIONNAIRES - {titre.libelle} de {ets.libelle}"
    cell.font = Font(bold=True, size=14)
    cell.alignment = Alignment(horizontal="center", vertical="center")

    row = PREMIERE_LIGNE

    thin = Side(style="thin", color="000000")
    bordure = Border(left=thin, right=thin, top=thin, bottom=thin)

    for col, (texte, largeur) in enumerate(zip(ENTETES, LARGEURS), start=1):
        c = ws.cell(row=LIGNE_ENTETE, column=col, value=texte)
        c.font = Font(bold=True, color="000000")  # couleur explicite : évite le texte blanc sur blanc
        c.fill = PatternFill("solid", fgColor="F2F2F2")
        c.alignment = Alignment(horizontal="center", vertical="center")
        c.border = bordure
        ws.column_dimensions[c.column_letter].width = largeur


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

    buffer = BytesIO()
    wb.save(buffer)
    return buffer.getvalue()