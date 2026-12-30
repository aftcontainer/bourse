import os
from io import BytesIO

from django.conf import settings
from django.db.models import Q
from django.utils import timezone
from openpyxl import Workbook
from openpyxl.drawing.image import Image
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

from mainapp.models import Operation

LOGO_PATH = os.path.join(settings.BASE_DIR, "static", "mainapp/logos", "logo_AFG_Bank.png")

LIBELLES_AJOUT = ("Souscription augmentation de capital", "Report des Actions")


def generer_historique_mouvements_excel(client, titre):
    operations = (
        Operation.objects
        .filter(Q(client=client) | Q(beneficiaire=client), titre=titre)
        .select_related("type_operation")
        .order_by("date_ordre")
    )

    wb = Workbook()
    ws = wb.active
    ws.title = "Historique"

    normal = Font(name="Arial", size=10)
    gras = Font(name="Arial", size=10, bold=True)
    centre = Alignment(horizontal="center", vertical="center", wrap_text=True)
    gauche = Alignment(horizontal="left", vertical="center", wrap_text=True)
    trait = Side(style="thin", color="000000")
    bordure = Border(left=trait, right=trait, top=trait, bottom=trait)
    gris = PatternFill("solid", fgColor="F2F2F2")

    for colonne, largeur in zip("ABCDEF", (16, 42, 20, 15, 15, 20)):
        ws.column_dimensions[colonne].width = largeur

    def ecrire(cellule, valeur, police=normal, alignement=gauche):
        ws[cellule] = valeur
        ws[cellule].font = police
        ws[cellule].alignment = alignement

    # En-tête : logos, date et titre
    ecrire("F1", f"Libreville, le {timezone.localdate():%d/%m/%Y}",
           alignement=Alignment(horizontal="right"))
    ws.row_dimensions[2].height = 45
    if os.path.exists(LOGO_PATH):
        for position in ("A2", "F2"):
            logo = Image(LOGO_PATH)
            logo.width, logo.height = 106, 53  # 28 mm x 14 mm
            ws.add_image(logo, position)
    ws.merge_cells("B2:E2")
    ecrire("B2", f"HISTORIQUE DES MOUVEMENTS\nTITRE : {titre.libelle.upper()}",
           Font(name="Arial", size=13, bold=True), centre)

    # Tableau des mouvements
    ligne_entete = 9
    entetes = ["Date", "Libellé mouvement", "Nbre avant transaction",
               "CREDIT", "DEBIT", "Nbre après transaction"]
    for colonne, texte in enumerate(entetes, start=1):
        ws.cell(row=ligne_entete, column=colonne, value=texte)

    solde = 0
    rangee = ligne_entete
    for op in operations:
        rangee += 1
        nb = op.nb_titre or 0
        est_beneficiaire = op.beneficiaire_id == client.pk
        type_libelle = op.type_operation.libelle if op.type_operation_id else None
        ajout_sans_credit = False

        if est_beneficiaire:
            avant = op.nbportefben
            credit, debit = nb, None
            solde = avant + nb
        elif type_libelle in LIBELLES_AJOUT:
            avant = solde
            credit, debit = None, nb
            ajout_sans_credit = True  # comme le PDF : colonne DEBIT mais ajouté au solde
            solde = avant + nb
        else:
            avant = op.nbportef
            credit, debit = None, nb
            solde = avant - nb

        if op.code_op in (603, 653):
            libelle = "Achat de titres" if est_beneficiaire else "Vente de titres"
        else:
            libelle = type_libelle or op.code_op or ""

        formule = f"=C{rangee}+E{rangee}" if ajout_sans_credit else f"=C{rangee}+D{rangee}-E{rangee}"
        date_ordre = op.date_ordre
        if date_ordre and hasattr(date_ordre, "hour"):
            if timezone.is_aware(date_ordre):
                date_ordre = timezone.localtime(date_ordre)
            date_ordre = date_ordre.date()

        for colonne, valeur in enumerate(
                [date_ordre, libelle, avant, credit, debit, formule], start=1):
            ws.cell(row=rangee, column=colonne, value=valeur)

    derniere = rangee
    ligne_total = derniere + 1
    a_des_lignes = derniere > ligne_entete
    premiere = ligne_entete + 1
    ws.cell(row=ligne_total, column=1, value="TOTAL :")
    ws.merge_cells(start_row=ligne_total, start_column=1, end_row=ligne_total, end_column=2)
    ws.cell(row=ligne_total, column=4, value=f"=SUM(D{premiere}:D{derniere})" if a_des_lignes else 0)
    ws.cell(row=ligne_total, column=5, value=f"=SUM(E{premiere}:E{derniere})" if a_des_lignes else 0)

    for ligne in ws.iter_rows(min_row=ligne_entete, max_row=ligne_total, max_col=6):
        for cellule in ligne:
            cellule.border = bordure
            cellule.font = gras if cellule.row in (ligne_entete, ligne_total) else normal
            cellule.alignment = gauche if cellule.column <= 2 else centre
            if cellule.row == ligne_entete:
                cellule.fill = gris
            elif cellule.column == 1:
                cellule.number_format = "dd/mm/yyyy"
            elif cellule.column >= 3:
                cellule.number_format = "#,##0"

    # Informations du titulaire
    nom_complet = (getattr(client, "nom_complet", None)
                   or f"{client.nom_client or ''} {client.prenom_client or ''}".strip())
    nominal = getattr(titre, "nominal", 0) or 0

    ecrire("A4", "Identifiant :")
    ecrire("B4", client.indentifiant or "-", gras)
    ecrire("A5", "Titulaire :")
    ecrire("B5", nom_complet.upper(), gras)
    ecrire("A6", "Adresse :")
    ecrire("B6", getattr(client, "adresse", "") or "")
    ecrire("C6", "Tél. :")
    ecrire("D6", str(getattr(client, "telephone", "") or ""))
    ecrire("A7", "Nb d'actions :")
    ecrire("B7", f"=F{derniere}" if a_des_lignes else 0, gras)
    ws["B7"].number_format = "#,##0"
    ecrire("C7", "Valeur nominale :")
    ecrire("D7", f"=B7*{nominal}", gras)
    ws["D7"].number_format = "#,##0"

    # Impression : A4, une page en largeur, en-tête du tableau répété
    ws.page_setup.paperSize = ws.PAPERSIZE_A4
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.page_setup.fitToHeight = 0
    ws.print_title_rows = f"{ligne_entete}:{ligne_entete}"

    buffer = BytesIO()
    wb.save(buffer)
    return buffer.getvalue()
