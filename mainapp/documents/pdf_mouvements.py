import os
from io import BytesIO
from xml.sax.saxutils import escape

from django.contrib.staticfiles import finders
from django.utils import timezone
from django.conf import settings

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    BaseDocTemplate, Frame, NextPageTemplate, PageTemplate,
    Paragraph, Table, TableStyle,
)

from mainapp.models import Etablissement, Titre

CENTRE = ParagraphStyle("c", fontName="Helvetica", fontSize=8, leading=10, alignment=1)
GAUCHE = ParagraphStyle("g", parent=CENTRE, alignment=0)
ENTETE = ParagraphStyle("e", parent=CENTRE, fontName="Helvetica-Bold")

LOGO = os.path.join(settings.BASE_DIR, "static", "mainapp/logos", "logo_AFG_Bank.png")
TITRE = "HISTORIQUE DES MOUVEMENTS"

FILTRES = {
    "banque": (Etablissement, "etablissement", "BANQUE"),
    "titre": (Titre, "titre", "TITRE"),
}


def valeur(v):
    return "" if v is None else str(v)


def ligne(op):
    """Seul endroit à adapter aux noms des champs de votre modèle."""
    return [
        op.date_ordre.strftime("%d/%m/%Y"),
        valeur(op.type_operation.libelle),
        valeur(op.nb_titre),
        valeur(op.client.nom_client+" "+op.client.prenom_client),
        valeur(op.etablissement.libelle),
        valeur(getattr(op, "nbportef", None)),
        valeur(getattr(op, "nbencours", None)),
        valeur(op.beneficiaire.nom_client+" "+op.beneficiaire.prenom_client or "Bénéficiaire inconnu"),
        valeur(getattr(op, "etablissement_ben", None)),
        valeur(getattr(op, "nbprtefben", None)),
        valeur(getattr(op, "tot_nbportefben", None)),
    ]


def construire_etat_mouvements(operations, debut, fin, sous_titre):
    """Retourne le PDF (bytes) des opérations pour la période donnée."""
    entetes = [
        "Date", "Libellé mouvement", "Nb titres<br/>échangés",
        "Initiateur de l'opération", "Banque", "Titres<br/>avant", "Titres<br/>après",
        "Bénéficiaire de l'opération", "Banque", "Titres<br/>avant", "Titres<br/>après",
    ]
    donnees = [[Paragraph(t, ENTETE) for t in entetes]]
    for op in operations:
        donnees.append([
            Paragraph(escape(texte), GAUCHE if i in (1, 3, 4, 7, 8) else CENTRE)
            for i, texte in enumerate(ligne(op))
        ])
    if len(donnees) == 1:
        donnees.append([Paragraph("Aucun mouvement sur cette période.", CENTRE)] + [""] * 10)

    largeurs = [w * mm for w in (19, 47, 17, 49, 18, 13, 13, 49, 18, 13, 13)]
    table = Table(donnees, colWidths=largeurs, repeatRows=1)
    style = [
        ("GRID", (0, 0), (-1, -1), 0.5, colors.black),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 3),
        ("RIGHTPADDING", (0, 0), (-1, -1), 3),
    ]
    if not len(operations):
        style.append(("SPAN", (0, 1), (-1, 1)))
    table.setStyle(TableStyle(style))

    largeur_page, hauteur_page = landscape(A4)

    def premiere_page(c, doc):
        c.saveState()
        logo = finders.find(LOGO)
        if logo:
            c.drawImage(logo, 12 * mm, hauteur_page - 35 * mm, width=48 * mm, height=22 * mm,
                        preserveAspectRatio=True, mask="auto")
        c.setFont("Helvetica", 9)
        c.drawRightString(largeur_page - 40 * mm, hauteur_page - 16 * mm,
                          f"Libreville, le {timezone.localdate():%d/%m/%Y}")
        c.setFont("Helvetica-Bold", 14)
        c.drawCentredString(largeur_page / 2, hauteur_page - 26 * mm, "HISTORIQUE DES MOUVEMENTS")
        c.setFont("Helvetica-Bold", 11)
        c.drawCentredString(largeur_page / 2, hauteur_page - 33 * mm, sous_titre)
        c.setFont("Helvetica", 11)
        c.drawString(18 * mm, hauteur_page - 50 * mm, "Période :")
        c.setFont("Helvetica-Bold", 11)
        c.drawString(38 * mm, hauteur_page - 50 * mm, f"du {debut:%d/%m/%Y} au {fin:%d/%m/%Y}")
        c.restoreState()
        numero(c, doc)

    def numero(c, doc):
        c.setFont("Helvetica", 8)
        c.drawRightString(largeur_page - 12 * mm, 7 * mm, f"Page {doc.page}")

    tampon = BytesIO()
    doc = BaseDocTemplate(tampon, pagesize=landscape(A4), title="Historique des mouvements")
    marge = 12 * mm
    largeur = largeur_page - 2 * marge
    doc.addPageTemplates([
        PageTemplate(id="premiere", onPage=premiere_page, frames=Frame(
            marge, marge, largeur, hauteur_page - 55 * mm - marge,
            leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)),
        PageTemplate(id="suite", onPage=numero, frames=Frame(
            marge, marge, largeur, hauteur_page - 2 * marge,
            leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)),
    ])
    doc.build([NextPageTemplate("suite"), table])

    return tampon.getvalue()