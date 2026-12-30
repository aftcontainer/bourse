import os
from io import BytesIO
from datetime import  date

from reportlab.lib.units import mm

from mainapp.models import Operation
from django.conf import settings
from django.db.models import Count, Sum, Q
from reportlab.lib.enums import TA_CENTER, TA_RIGHT
from reportlab.lib.pagesizes import A4


from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors
from reportlab.platypus import (
    Image,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle
)

from mainapp.services import formater_nombre

LOGO_PATH = os.path.join(settings.BASE_DIR, "static", "mainapp/logos", "logo_AFG_Bank.png")
LOGO_PATH_SEEG = os.path.join(settings.BASE_DIR, "static", "mainapp/logos", "logo_SEEG.png")

def generer_historique_mouvements_pdf(client, titre):
    operations = (
        Operation.objects
        .filter(
            Q(client=client) | Q(beneficiaire=client),
            titre=titre,
        )
        .order_by("date_ordre")
    )

    lignes = []
    solde = 0
    total_credit = 0
    total_debit = 0

    for op in operations:
        avant = solde
        nb = op.nb_titre or 0

        est_beneficiaire = (op.beneficiaire_id == client.pk)

        if est_beneficiaire:
            avant = op.nbportefben
            solde = avant
            credit, debit = nb, None
            solde += nb
        else:
            credit, debit = None, nb
            if op.type_operation.libelle == "Souscription augmentation de capital" or op.type_operation.libelle == "Report des Actions":
                solde += nb
            else:
                avant = op.nbportef
                solde = avant
                solde -= nb

        total_credit += credit or 0
        total_debit += debit or 0
        if op.code_op == 603 or op.code_op == 653:
            if est_beneficiaire:
                libelle = "Achat de titres"
            else:
                libelle = "Vente de titres"
        else:
            libelle = op.type_operation.libelle if op.type_operation_id else (op.code_op or "")

        lignes.append([
            op.date_ordre.strftime("%d/%m/%Y") if op.date_ordre else "",
            libelle,
            avant,
            credit,
            debit,
            solde,
        ])

    nombre_actions_final = solde
    valeur_nominale_unitaire = getattr(titre, "nominal", 0) or 0
    valeur_nominale_totale = nombre_actions_final * valeur_nominale_unitaire

    buffer = BytesIO()

    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        topMargin=15 * mm,
        bottomMargin=15 * mm,
        leftMargin=15 * mm,
        rightMargin=15 * mm,
    )

    styles = getSampleStyleSheet()
    style_normal = ParagraphStyle("normal", parent=styles["Normal"], fontSize=9)
    style_titre = ParagraphStyle(
        "titre", parent=styles["Heading1"], alignment=TA_CENTER,
        fontSize=13, spaceAfter=2,
    )
    style_soustitre = ParagraphStyle(
        "soustitre", parent=styles["Normal"], alignment=TA_CENTER,
        fontSize=10, fontName="Helvetica-Bold",
    )
    style_date_droite = ParagraphStyle("date_droite", parent=style_normal, alignment=TA_RIGHT)

    story = []

    # --- En-tête : logo gauche, titre centré, logo droite, date en haut à droite ---
    date_str = f"Libreville, le {date.today().strftime('%d/%m/%Y')}"
    story.append(Paragraph(date_str, style_date_droite))
    story.append(Spacer(1, 4))

    if os.path.exists(LOGO_PATH):
        # img_droite = LOGO_PATH
        # img_gauche = LOGO_PATH
        # if titre.old_id == 1:
        #     img_droite = LOGO_PATH_SEEG
        # elif titre.old_id == 2:
        #     img_droite = LOGO_PATH
        logo_gauche = Image(LOGO_PATH, width=28 * mm, height=14 * mm)
        logo_droite = Image(LOGO_PATH, width=28 * mm, height=14 * mm)
    else:
        logo_gauche = Paragraph("", style_normal)
        logo_droite = Paragraph("", style_normal)

    titre_bloc = [
        Paragraph("HISTORIQUE DES MOUVEMENTS", style_titre),
        Paragraph(f"TITRE : {titre.libelle.upper()}", style_soustitre),
    ]

    entete_table = Table(
        [[logo_gauche, titre_bloc, logo_droite]],
        colWidths=[35 * mm, 110 * mm, 35 * mm],
    )
    entete_table.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ALIGN", (0, 0), (0, 0), "LEFT"),
        ("ALIGN", (2, 0), (2, 0), "RIGHT"),
    ]))
    story.append(entete_table)
    story.append(Spacer(1, 10))

    # --- Informations du titulaire ---
    nom_complet = getattr(client, "nom_complet", None) or f"{client.nom_client} {client.prenom_client}".strip()
    adresse = getattr(client, "adresse", "") or ""
    telephone = getattr(client, "telephone", "") or ""

    info_data = [
        [Paragraph(f"Identifiant : <b>{client.indentifiant or '-'}</b>", style_normal), ""],
        [Paragraph(f"Nom du titulaire : <b>{nom_complet.upper()}</b>", style_normal), ""],
        [Paragraph(f"Adresse : {adresse}", style_normal),
         Paragraph(f"Tél. : {telephone}", style_normal)],
        [Paragraph(f"Nombre d'actions : <b>{formater_nombre(nombre_actions_final)}</b>", style_normal),
         Paragraph(f"Valeur nominale : <b>{formater_nombre(valeur_nominale_totale)}</b>", style_normal)],
    ]
    info_table = Table(info_data, colWidths=[110 * mm, 70 * mm])
    info_table.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 2),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
    ]))
    story.append(info_table)
    story.append(Spacer(1, 10))

    entetes = ["Date", "Libellé mouvement", "Nbre avant\ntransaction", "CREDIT", "DEBIT", "Nbre après\ntransaction"]
    data = [entetes]
    for date_str_ligne, libelle, avant, credit, debit, apres in lignes:
        data.append([
            date_str_ligne,
            libelle,
            avant,
            credit,
            debit,
            apres,
        ])
    data.append(["", "TOTAL :", "", formater_nombre(total_credit) , formater_nombre(total_debit), ""])

    col_widths = [22 * mm, 55 * mm, 28 * mm, 20 * mm, 20 * mm, 28 * mm]
    mouvements_table = Table(data, colWidths=col_widths, repeatRows=1)

    style_commands = [
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8.5),
        ("BACKGROUND", (0, 0), (-1, 0), colors.whitesmoke),
        ("ALIGN", (2, 0), (-1, -1), "CENTER"),
        ("ALIGN", (0, 0), (1, -1), "LEFT"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("GRID", (0, 0), (-1, -2), 0.5, colors.black),
        ("BOX", (0, 0), (-1, -1), 0.75, colors.black),
        ("LINEABOVE", (0, -1), (-1, -1), 1, colors.black),
        ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
        ("SPAN", (0, -1), (1, -1)),  # fusionne Date + Libellé sur la ligne TOTAL
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]
    mouvements_table.setStyle(TableStyle(style_commands))
    story.append(mouvements_table)

    doc.title = f"Historique des mouvements - {client.nom_client} {client.prenom_client}"
    doc.author = "AFG Bank"
    doc.subject = "Historique des mouvements de titres"

    doc.build(story)
    buffer.seek(0)
    return buffer.getvalue()