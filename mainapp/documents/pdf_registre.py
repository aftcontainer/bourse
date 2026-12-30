import os
from io import BytesIO
from datetime import datetime, date
from django.conf import settings
from django.db.models import Count, Sum, Q
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import cm

from mainapp.models import Titre, Portefeuille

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

from mainapp.services import formater_nombre, formater_pourcentage

LOGO_PATH = os.path.join(settings.BASE_DIR, "static", "mainapp/logos", "logo_AFG_Bank.png")
LOGO_PATH_SEEG = os.path.join(settings.BASE_DIR, "static", "mainapp/logos", "logo_SEEG.png")

def construire_pdf_registre_central(public_id, buffer=None, logo_path=LOGO_PATH):
    titre = Titre.objects.get(public_id=public_id)
    nom_titre = titre.libelle
    if titre.old_id == 1:
        logo_path = LOGO_PATH_SEEG
    elif titre.old_id == 2:
        logo_path = LOGO_PATH

    lignes = (
        Portefeuille.objects
        .filter(titre=titre, nb_titre__gt=0)
        .values("client__banque__libelle")
        .annotate(
            nb_actionnaires=Count("client", distinct=True),
            nombre_titres=Sum("nb_titre"),
        )
        .order_by("client__banque__libelle")
    )

    total_titres = sum(l["nombre_titres"] or 0 for l in lignes)
    total_actionnaires = sum(l["nb_actionnaires"] or 0 for l in lignes)

    # --- Construction du document ---
    output = buffer if buffer is not None else BytesIO()
    doc = SimpleDocTemplate(
        output,
        pagesize=A4,
        topMargin=1.5 * cm,
        bottomMargin=1.5 * cm,
        leftMargin=2 * cm,
        rightMargin=2 * cm,
    )
    styles = getSampleStyleSheet()
    story = []

    titre_style = ParagraphStyle(
        "TitreDoc", parent=styles["Title"], fontSize=14, alignment=TA_CENTER, leading=18,
    )
    label_style = ParagraphStyle("Label", parent=styles["Normal"], fontSize=10)
    label_centre_style = ParagraphStyle(
        "LabelCentre", parent=styles["Normal"], fontSize=10, alignment=TA_CENTER,
    )

    # En-tête : titre du document centré + logo optionnel à droite
    if logo_path:
        entete = Table(
            [[
                "",
                Paragraph("REGISTRE CENTRAL DES<br/>ACTIONS PAR AFFILIES", titre_style),
                Image(logo_path, width=3 * cm, height=1.8 * cm),
            ]],
            colWidths=[3 * cm, 11 * cm, 3 * cm],
        )
        entete.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE")]))
        story.append(entete)
    else:
        story.append(Paragraph("REGISTRE CENTRAL DES ACTIONS PAR AFFILIES", titre_style))

    story.append(Spacer(1, 0.7 * cm))

    date_str = datetime.now().strftime("%d/%m/%Y %H:%M:%S")
    story.append(Paragraph(f"EN DATE DU :&nbsp;&nbsp;&nbsp;{date_str}", label_centre_style))
    story.append(Spacer(1, 0.4 * cm))
    story.append(Paragraph(f"VALEUR :&nbsp;&nbsp;<b>{nom_titre.upper()}</b>", label_style))
    story.append(Spacer(1, 0.5 * cm))

    # Tableau des résultats
    entetes = ["Etablissement", "Nb d'actionnaires", "Nombre de titres", "Pourcentage"]
    table_data = [entetes]

    for ligne in lignes:
        nb_titres_etab = ligne["nombre_titres"] or 0
        pourcentage = (nb_titres_etab / total_titres * 100) if total_titres else 0
        table_data.append([
            ligne[f"client__banque__libelle"],
            str(ligne["nb_actionnaires"]),
            formater_nombre(nb_titres_etab),
            formater_pourcentage(pourcentage),
        ])

    # Ligne de totaux (sans pourcentage, comme dans le modèle)
    table_data.append(["", str(total_actionnaires), formater_nombre(total_titres), ""])

    # Largeur totale disponible = largeur A4 (21cm) - marges gauche/droite (2cm + 2cm) = 17cm
    table = Table(table_data, colWidths=[6 * cm, 3.8 * cm, 4.2 * cm, 3 * cm])
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#D9D9D9")),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.black),
        ("ALIGN", (1, 0), (-1, -1), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    story.append(table)
    doc.title = "Registre central"
    doc.build(story)
    if buffer is None:
        output.seek(0)
    return output