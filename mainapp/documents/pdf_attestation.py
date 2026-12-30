import os
from django.conf import settings
from xml.sax.saxutils import escape

from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


LOGO_PATH = os.path.join(settings.BASE_DIR, "static", "mainapp/logos", "logo_AFG_Bank.png")


def _style(nom, taille=10.5, **options):
    options.setdefault("fontName", "Helvetica")
    return ParagraphStyle(nom, fontSize=taille, leading=taille * 1.5, **options)


def _lire(element, cle):
    """Lit une valeur dans un dictionnaire ou un objet."""
    if isinstance(element, dict):
        return element.get(cle, "")
    return getattr(element, cle, "")


def _logo(chemin, largeur=135):
    """Charge le logo en conservant ses proportions."""
    largeur_px, hauteur_px = ImageReader(chemin).getSize()
    image = Image(chemin, width=largeur, height=largeur * hauteur_px / largeur_px)
    image.hAlign = "LEFT"
    return image


def generer_pdf_attestation(sortie, context):
    client = context["client"]

    normal = _style("normal", alignment=TA_JUSTIFY, spaceBefore=13, spaceAfter=13)
    date_style = _style("date", 13.5, alignment=TA_RIGHT)
    titre = _style("titre", 16.5, fontName="Helvetica-Bold", alignment=TA_CENTER,
                   spaceBefore=52, spaceAfter=52)
    nom = _style("nom", 16.5, fontName="Helvetica-Bold", alignment=TA_CENTER,
                 spaceBefore=18, spaceAfter=8)
    compte = _style("compte", 15, alignment=TA_CENTER, spaceAfter=13)
    ligne = _style("ligne", leftIndent=10, firstLineIndent=-10, spaceAfter=9)

    doc = SimpleDocTemplate(
        sortie, pagesize=A4, title="Attestation de titre",
        leftMargin=20 * mm, rightMargin=20 * mm,
        topMargin=25 * mm, bottomMargin=25 * mm,
    )

    # En-tête : logo à gauche, date à droite
    entete = Table(
        [[_logo(LOGO_PATH),
          Paragraph(f"Libreville, le {context['date']}", date_style)]],
        colWidths=[(doc.width - 12) / 2] * 2,  # 12 pt = marges internes du cadre
    )
    entete.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
    ]))

    nom_complet = f"{client.nom_client or ''} {client.prenom_client or ''}".strip()

    story = [
        entete,
        Spacer(1, 30),
        Paragraph("<u>ATTESTATION DE TITRE</u>", titre),
        Paragraph("Nous soussignés AFGbank GABON BP. 2241 Libreville, "
                  "attestons par la présente que", normal),
        Paragraph(escape(nom_complet), nom),
        Paragraph(f"est titulaire d'un compte actionnaire "
                  f"N°<b>{context['num_client']}</b>", compte),
        Paragraph(f"A ce jour l'intéressé détient <b>{context['total_actions']}</b> "
                  f"({escape(context['total_actions_lettres'])}) "
                  f"actions réparties comme suit :", normal),
        Spacer(1, 15),
    ]

    # client.index peut être une méthode, une propriété ou une relation
    index = client.index
    if hasattr(index, "all"):
        index = index.all()
    elif callable(index):
        index = index()

    for ind in index or []:
        story.append(Paragraph(
            f"- {_lire(ind, 'quantite')} actions allant du numéro "
            f"{_lire(ind, 'debut_index')} au {_lire(ind, 'fin_index')}", ligne))

    story += [
        Spacer(1, 20),
        Paragraph("Cette attestation est délivrée à la demande de "
                  "l'intéressé(e) pour servir et valoir ce que de droit.", normal),
    ]

    doc.build(story)