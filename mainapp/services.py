import os
from io import BytesIO
from django.utils import timezone
from django.db import transaction
from reportlab.lib.enums import TA_CENTER,TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors
from reportlab.lib.units import mm
from reportlab.platypus import (
    Image,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle, HRFlowable,
)
from datetime import datetime, date

from mainapp.models import IndexTitre, Titre, Portefeuille, Operation

from django.conf import settings

from mainapp.utils import generer_numero_certificat

LOGO_PATH = os.path.join(settings.BASE_DIR, "static", "mainapp/logos", "logo_AFG_Bank.png")
LOGO_PATH_SEEG = os.path.join(settings.BASE_DIR, "static", "mainapp/logos", "logo_SEEG.png")

from reportlab.lib.units import cm

from num2words import num2words


class GestionIndexTitre:

    @staticmethod
    def vendre(vendeur, acheteur, titre, quantite):

        plages = (
            IndexTitre.objects
            .select_for_update()
            .filter(
                client=vendeur,
                titre=titre,
                statut_tire=1
            )
            .order_by("debut_index")
        )

        restant = quantite

        nouvelles_plages = []

        with transaction.atomic():

            for plage in plages:

                if restant == 0:
                    break

                taille = plage.fin_index - plage.debut_index + 1

                # toute la plage est vendue
                if taille <= restant:

                    nouvelles_plages.append(
                        IndexTitre(
                            client=acheteur,
                            etablissement=plage.etablissement,
                            titre=titre,
                            debut_index=plage.debut_index,
                            fin_index=plage.fin_index,
                            statut_tire=1,
                            indordre=plage.indordre
                        )
                    )

                    restant -= taille

                    plage.delete()

                # découpage
                else:

                    debut_transfert = plage.debut_index
                    fin_transfert = plage.debut_index + restant - 1

                    nouvelles_plages.append(
                        IndexTitre(
                            client=acheteur,
                            etablissement=plage.etablissement,
                            titre=titre,
                            debut_index=debut_transfert,
                            fin_index=fin_transfert,
                            statut_tire=1,
                            indordre=plage.indordre
                        )
                    )

                    plage.debut_index = fin_transfert + 1
                    plage.save(update_fields=["debut_index"])

                    restant = 0

            if restant > 0:
                raise ValueError("Le vendeur ne possède pas suffisamment de titres.")

            IndexTitre.objects.bulk_create(nouvelles_plages)

            GestionIndexTitre.fusionner(acheteur, titre)
            GestionIndexTitre.fusionner(vendeur, titre)

    @staticmethod
    def fusionner(client, titre):

        plages = list(
            IndexTitre.objects.filter(
                client=client,
                titre=titre
            ).order_by("debut_index")
        )

        if len(plages) < 2:
            return

        precedente = plages[0]

        for plage in plages[1:]:

            if precedente.fin_index + 1 == plage.debut_index:

                precedente.fin_index = plage.fin_index
                precedente.save(update_fields=["fin_index"])

                plage.delete()

            else:
                precedente = plage


def nombre_en_lettres(n):
    if n == 0:
        return "zéro"

    unites = [
        "", "un", "deux", "trois", "quatre",
        "cinq", "six", "sept", "huit", "neuf"
    ]

    dizaines = [
        "", "", "vingt", "trente", "quarante",
        "cinquante", "soixante", "soixante-dix",
        "quatre-vingt", "quatre-vingt-dix"
    ]


    def moins_de_mille(n):

        if n < 10:
            return unites[n]


        if n < 20:
            return [
                "dix",
                "onze",
                "douze",
                "treize",
                "quatorze",
                "quinze",
                "seize",
                "dix-sept",
                "dix-huit",
                "dix-neuf"
            ][n - 10]


        if n < 100:

            dizaine = n // 10
            reste = n % 10

            if dizaine == 7:
                return "soixante-" + moins_de_mille(10 + reste)

            if dizaine == 9:
                return "quatre-vingt-" + moins_de_mille(10 + reste)

            if reste == 0:

                if dizaine == 8:
                    return "quatre-vingts"

                return dizaines[dizaine]


            if reste == 1 and dizaine not in [8]:
                return dizaines[dizaine] + " et un"


            return dizaines[dizaine] + "-" + unites[reste]


        centaine = n // 100
        reste = n % 100


        if centaine == 1:
            texte = "cent"
        else:
            texte = unites[centaine] + " cent"


        if reste == 0 and centaine > 1:
            texte += "s"


        if reste:
            texte += " " + moins_de_mille(reste)


        return texte

    if n < 1000:
        return moins_de_mille(n)

    if n < 1_000_000:

        mille = n // 1000
        reste = n % 1000

        if mille == 1:
            texte = "mille"
        else:
            texte = moins_de_mille(mille) + " mille"


        if reste:
            texte += " " + moins_de_mille(reste)


        return texte



    if n < 1_000_000_000:

        million = n // 1_000_000
        reste = n % 1_000_000


        texte = moins_de_mille(million)

        if million > 1:
            texte += " millions"
        else:
            texte += " million"


        if reste:
            texte += " " + nombre_en_lettres(reste)


        return texte


    return str(n)

def formater_nombre(n):
    """Formate un entier avec espace comme séparateur de milliers (ex: 2 388)."""
    return f"{n:,}".replace(",", " ")

def formater_pourcentage(p):
    """Formate un pourcentage avec virgule française (ex: 94,70 %)."""
    return f"{p:.2f} %".replace(".", ",")



# def generer_historique_mouvements_pdf(client, titre):
#     operations = (
#         Operation.objects
#         .filter(
#             Q(client=client) | Q(beneficiaire=client),
#             titre=titre,
#         )
#         .order_by("date_ordre")
#     )
#
#     lignes = []
#     solde = 0
#     total_credit = 0
#     total_debit = 0
#
#     for op in operations:
#         avant = solde
#         nb = op.nb_titre or 0
#
#         if op.sens == "C":
#             credit, debit = nb, None
#             solde += nb
#         else:  # op.sens == "D"
#             credit, debit = None, nb
#             solde -= nb
#
#         total_credit += credit or 0
#         total_debit += debit or 0
#
#         libelle = op.type_operation.libelle if op.type_operation_id else (op.code_op or "")
#
#         lignes.append([
#             op.date_ordre.strftime("%d/%m/%Y") if op.date_ordre else "",
#             libelle,
#             avant,
#             credit,
#             debit,
#             solde,
#         ])
#
#     nombre_actions_final = solde
#     valeur_nominale_unitaire = getattr(titre, "nominal", 0) or 0
#     valeur_nominale_totale = nombre_actions_final * valeur_nominale_unitaire
#
#     buffer = BytesIO()
#
#     doc = SimpleDocTemplate(
#         buffer,
#         pagesize=A4,
#         topMargin=15 * mm,
#         bottomMargin=15 * mm,
#         leftMargin=15 * mm,
#         rightMargin=15 * mm,
#     )
#
#     styles = getSampleStyleSheet()
#     style_normal = ParagraphStyle("normal", parent=styles["Normal"], fontSize=9)
#     style_titre = ParagraphStyle(
#         "titre", parent=styles["Heading1"], alignment=TA_CENTER,
#         fontSize=13, spaceAfter=2,
#     )
#     style_soustitre = ParagraphStyle(
#         "soustitre", parent=styles["Normal"], alignment=TA_CENTER,
#         fontSize=10, fontName="Helvetica-Bold",
#     )
#     style_date_droite = ParagraphStyle("date_droite", parent=style_normal, alignment=TA_RIGHT)
#
#     story = []
#
#     # --- En-tête : logo gauche, titre centré, logo droite, date en haut à droite ---
#     date_str = f"Libreville, le {date.today().strftime('%d/%m/%Y')}"
#     story.append(Paragraph(date_str, style_date_droite))
#     story.append(Spacer(1, 4))
#
#     if os.path.exists(LOGO_PATH):
#         logo_gauche = Image(LOGO_PATH, width=28 * mm, height=14 * mm)
#         logo_droite = Image(LOGO_PATH, width=28 * mm, height=14 * mm)
#     else:
#         logo_gauche = Paragraph("", style_normal)
#         logo_droite = Paragraph("", style_normal)
#
#     titre_bloc = [
#         Paragraph("HISTORIQUE DES MOUVEMENTS", style_titre),
#         Paragraph(f"TITRE : {titre.libelle.upper()}", style_soustitre),
#     ]
#
#     entete_table = Table(
#         [[logo_gauche, titre_bloc, logo_droite]],
#         colWidths=[35 * mm, 110 * mm, 35 * mm],
#     )
#     entete_table.setStyle(TableStyle([
#         ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
#         ("ALIGN", (0, 0), (0, 0), "LEFT"),
#         ("ALIGN", (2, 0), (2, 0), "RIGHT"),
#     ]))
#     story.append(entete_table)
#     story.append(Spacer(1, 10))
#
#     # --- Informations du titulaire ---
#     nom_complet = getattr(client, "nom_complet", None) or f"{client.nom_client} {client.prenom_client}".strip()
#     adresse = getattr(client, "adresse", "") or ""
#     telephone = getattr(client, "telephone", "") or ""
#
#     info_data = [
#         [Paragraph(f"Identifiant : <b>{client.indentifiant}</b>", style_normal), ""],
#         [Paragraph(f"Nom du titulaire : <b>{nom_complet.upper()}</b>", style_normal), ""],
#         [Paragraph(f"Adresse : {adresse}", style_normal),
#          Paragraph(f"Tél. : {telephone}", style_normal)],
#         [Paragraph(f"Nombre d'actions : <b>{formater_nombre(nombre_actions_final)}</b>", style_normal),
#          Paragraph(f"Valeur nominale : <b>{formater_nombre(valeur_nominale_totale)}</b>", style_normal)],
#     ]
#     info_table = Table(info_data, colWidths=[110 * mm, 70 * mm])
#     info_table.setStyle(TableStyle([
#         ("VALIGN", (0, 0), (-1, -1), "TOP"),
#         ("TOPPADDING", (0, 0), (-1, -1), 2),
#         ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
#     ]))
#     story.append(info_table)
#     story.append(Spacer(1, 10))
#
#     entetes = ["Date", "Libellé mouvement", "Nbre avant\ntransaction", "CREDIT", "DEBIT", "Nbre après\ntransaction"]
#     data = [entetes]
#     for date_str_ligne, libelle, avant, credit, debit, apres in lignes:
#         data.append([
#             date_str_ligne,
#             libelle,
#             avant,
#             credit,
#             debit,
#             apres,
#         ])
#     data.append(["", "TOTAL :", "", formater_nombre(total_credit), formater_nombre(total_debit), ""])
#
#     col_widths = [22 * mm, 55 * mm, 28 * mm, 20 * mm, 20 * mm, 28 * mm]
#     mouvements_table = Table(data, colWidths=col_widths, repeatRows=1)
#
#     style_commands = [
#         ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
#         ("FONTSIZE", (0, 0), (-1, -1), 8.5),
#         ("BACKGROUND", (0, 0), (-1, 0), colors.whitesmoke),
#         ("ALIGN", (2, 0), (-1, -1), "CENTER"),
#         ("ALIGN", (0, 0), (1, -1), "LEFT"),
#         ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
#         ("GRID", (0, 0), (-1, -2), 0.5, colors.black),
#         ("BOX", (0, 0), (-1, -1), 0.75, colors.black),
#         ("LINEABOVE", (0, -1), (-1, -1), 1, colors.black),
#         ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
#         ("SPAN", (0, -1), (1, -1)),  # fusionne Date + Libellé sur la ligne TOTAL
#         ("TOPPADDING", (0, 0), (-1, -1), 4),
#         ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
#     ]
#     mouvements_table.setStyle(TableStyle(style_commands))
#     story.append(mouvements_table)
#
#     doc.build(story)
#     buffer.seek(0)
#     return buffer.getvalue()




def formater_nombre(n):
    if n is None:
        return ""
    return f"{n:,}".replace(",", " ")


def nombre_en_lettres_fr(n):
    texte = num2words(n, lang="fr")
    texte = texte.replace("-", " ")
    return texte[0].upper() + texte[1:]


def _construire_styles():
    styles_base = getSampleStyleSheet()
    style_normal = ParagraphStyle("normal", parent=styles_base["Normal"], fontSize=9.5, leading=13)
    style_titre = ParagraphStyle(
        "titre", parent=styles_base["Heading1"], alignment=TA_CENTER,
        fontSize=13, spaceAfter=2,
    )
    style_soustitre = ParagraphStyle(
        "soustitre", parent=style_normal, alignment=TA_CENTER,
        fontSize=10, fontName="Helvetica-Bold",
    )
    style_date_droite = ParagraphStyle("date_droite", parent=style_normal, alignment=TA_RIGHT)
    style_montant = ParagraphStyle(
        "montant", parent=style_normal, fontName="Helvetica-Bold", fontSize=10.5,
    )
    return style_normal, style_titre, style_soustitre, style_date_droite, style_montant


def _construire_bloc_certificat(portefeuille, styles, numero_certificat):
    """Construit les flowables composant UN exemplaire du certificat."""
    style_normal, style_titre, style_soustitre, style_date_droite, style_montant = styles

    client = portefeuille.client
    titre = portefeuille.titre

    nb_actions = portefeuille.nb_titre
    valeur_nominale_unitaire = getattr(titre, "nominal", 0) or 0
    valeur_nominale_totale = nb_actions * valeur_nominale_unitaire

    story = []

    date_str = f"Libreville, le {date.today().strftime('%d/%m/%Y')}"
    story.append(Paragraph(date_str, style_date_droite))
    story.append(Spacer(1, 4))

    if os.path.exists(LOGO_PATH):
        logo_gauche = Image(LOGO_PATH, width=26 * mm, height=13 * mm)
        logo_droite = Image(LOGO_PATH, width=26 * mm, height=13 * mm)
    else:
        logo_gauche = Paragraph("", style_normal)
        logo_droite = Paragraph("", style_normal)

    titre_bloc = [
        Paragraph(f"Certificat d'Actions du Titre {titre.libelle.upper()}", style_titre),
        Paragraph(f"N° : {numero_certificat}", style_soustitre),
    ]

    entete_table = Table(
        [[logo_gauche, titre_bloc, logo_droite]],
        colWidths=[33 * mm, 112 * mm, 33 * mm],
    )
    entete_table.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ALIGN", (0, 0), (0, 0), "LEFT"),
        ("ALIGN", (2, 0), (2, 0), "RIGHT"),
    ]))
    story.append(entete_table)
    story.append(Spacer(1, 10))

    # --- Titulaire ---
    nom_complet = getattr(client, "nom_complet", None) or f"{client.nom_client} {client.prenom_client}".strip()
    adresse = getattr(client, "adresse", "") or ""
    telephone = getattr(client, "tel_client", "") or ""

    titulaire_table = Table(
        [
            [Paragraph(f"Nom du titulaire : <b>{nom_complet}</b>", style_normal), ""],
            [Paragraph(f"Adresse : {adresse}", style_normal),
             Paragraph(f"Tél. : {telephone}", style_normal)],
        ],
        colWidths=[110 * mm, 68 * mm],
    )
    titulaire_table.setStyle(TableStyle([
        ("TOPPADDING", (0, 0), (-1, -1), 2),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    story.append(titulaire_table)
    story.append(Spacer(1, 6))

    lettres = nombre_en_lettres_fr(nb_actions)
    libelle_action = "action nominative" if nb_actions == 1 else "actions nominatives"

    propriete_table = Table(
        [[
            Paragraph("Est propriétaire de", style_normal),
            Paragraph(f"<b>{lettres}</b>", style_montant),
            Paragraph(f"{libelle_action} de F CFA", style_normal),
        ]],
        colWidths=[35 * mm, 75 * mm, 68 * mm],
    )
    propriete_table.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ALIGN", (1, 0), (1, 0), "CENTER"),
    ]))
    story.append(propriete_table)
    story.append(Spacer(1, 2))

    valeur_table = Table(
        [[
            Paragraph(f"<b>{formater_nombre(valeur_nominale_totale)}</b>", style_montant),
            Paragraph("comme indiquées ci-dessous :", style_normal),
        ]],
        colWidths=[35 * mm, 143 * mm],
    )
    story.append(valeur_table)
    story.append(Spacer(1, 10))

    # --- Tableau Identifiant actionnaire / Nombre d'actions (centré) ---
    id_table = Table(
        [
            ["Identifiant actionnaire", "Nombre d'actions"],
            [str(client.get_id()), str(nb_actions)],
        ],
        colWidths=[45 * mm, 45 * mm],
        hAlign="CENTER",
    )
    id_table.setStyle(TableStyle([
        ("GRID", (0, 0), (-1, -1), 0.75, colors.black),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("FONTNAME", (0, 1), (-1, 1), "Helvetica-Bold"),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(id_table)
    story.append(Spacer(1, 12))

    story.append(Paragraph(
        "Ce certificat annule et remplace tous les autres certificats précédemment délivrés par AFG Bank",
        style_normal,
    ))
    story.append(Spacer(1, 22))

    signatures_table = Table(
        [["Signature", "Signature"]],
        colWidths=[89 * mm, 89 * mm],
    )
    signatures_table.setStyle(TableStyle([
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
    ]))
    story.append(signatures_table)

    return story


def generer_certificat_actions_pdf(portefeuille):
    buffer = BytesIO()

    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        topMargin=12 * mm,
        bottomMargin=12 * mm,
        leftMargin=15 * mm,
        rightMargin=15 * mm,
    )

    styles = _construire_styles()
    story = []

    numero_certificat = generer_numero_certificat()

    story.extend(_construire_bloc_certificat(portefeuille, styles, numero_certificat))

    story.append(Spacer(1, 22 * mm))
    story.append(HRFlowable(width="100%", thickness=0.75, color=colors.black))
    story.append(Spacer(1, 22 * mm))

    story.extend(_construire_bloc_certificat(portefeuille, styles, numero_certificat))

    doc.title = f"Certificat d'actions - {portefeuille.client.nom_client} {portefeuille.client.prenom_client}"
    doc.author = "AFG Bank"
    doc.subject = "Historique des mouvements de titres"

    doc.build(story)
    buffer.seek(0)
    return buffer.getvalue()

def fmt_montant(valeur):
    if valeur is None:
        valeur = 0
    entier = int(round(valeur))
    s = f"{entier:,}".replace(",", " ")
    return f"{s} FCFA"


def fmt_pct(valeur):
    if valeur is None:
        return ""
    if float(valeur) == int(valeur):
        return f"{int(valeur)}%"
    return f"{valeur}%"







def _client_lines(client, adresse_extra=None):
    lines = [str(client)]
    if adresse_extra:
        lines.extend(adresse_extra)
    return lines


def _safe_call(value, default=""):
    if callable(value):
        value = value()
    return value if value not in (None, "") else default


def build_contexts_from_operation(operation):

    date_str = operation.date_ordre.strftime("%d/%m/%Y") if operation.date_ordre else ""

    montant_operation = operation.cours_operation or 0
    nb_actions = operation.nb_titre or 0
    total = operation.brut if operation.brut is not None else montant_operation * nb_actions

    commission_ht = operation.commission or 0
    tva = operation.tax or 0
    css = float(operation.css or 0)
    commission_ttc = commission_ht + tva + css

    if operation.cours_operation > operation.titre.nominal:
        plus_val = operation.cours_operation - operation.titre.nominal
    else:
        plus_val = 0

    ircm_montant = operation.ircm*nb_actions or 0

    if (operation.sens or "").upper().startswith("VENTE"):
        vendeur_client = operation.beneficiaire
        acheteur_client = operation.client
    else:
        vendeur_client = operation.client
        acheteur_client = operation.beneficiaire
    if operation.type_operation.libelle == "Transfert de titres":
        montant_credit_vendeur = 0
        montant_debit_acheteur = 0
    else:
        montant_credit_vendeur = total - commission_ttc - ircm_montant
        montant_debit_acheteur = total + commission_ttc

    op_labelle_vend = "Vente de titres"
    op_labelle_ben = "Achat"
    if operation.type_operation.libelle == "Transfert de titres":
        op_labelle_vend = "Transfert de titres"
        op_labelle_ben = "Transfert de titres"




    vendeur_ctx = {
        "date": date_str,
        "operation_label": op_labelle_vend,
        "sens": "CREDIT",
        "client_lines": _client_lines(vendeur_client),
        "numero_client": _safe_call(getattr(vendeur_client, "numero_client", "")),
        "numero_compte": _safe_call(getattr(vendeur_client, "num_compte", "")),
        "montant_operation": montant_operation,
        "nb_actions": nb_actions,
        "total": total,
        "commission_ht_pct": 1,
        "commission_ht": commission_ht,
        "tva_pct": 18,
        "tva": tva,
        "css_pct": 1,
        "css": css,
        "commission_ttc": commission_ttc,
        "plus_value_pct": 0,
        "plus_value_nb": plus_val,
        "plus_value_montant": plus_val*nb_actions,
        "ircm_pct": 20,
        "ircm_montant": ircm_montant,
        "montant_final": montant_credit_vendeur,
        "label_final": "Crédit compte client",
    }

    acheteur_ctx = {
        "date": date_str,
        "operation_label": op_labelle_ben,
        "sens": "DEBIT",
        "client_lines": _client_lines(acheteur_client),
        "numero_client": _safe_call(getattr(acheteur_client, "numero_client", "")),
        "numero_compte": _safe_call(getattr(acheteur_client, "num_compte", "")),
        "montant_operation": montant_operation,
        "nb_actions": nb_actions,
        "total": total,
        "commission_ht_pct": 1,
        "commission_ht": commission_ht,
        "tva_pct": 18,
        "tva": tva,
        "css_pct": 1,
        "css": css,
        "commission_ttc": commission_ttc,
        "plus_value_pct": None,
        "plus_value_nb": None,
        "plus_value_montant": None,
        "ircm_pct": 20,
        "ircm_montant": 0,
        "montant_final": montant_debit_acheteur,
        "label_final": "Débit compte client",
    }

    return vendeur_ctx, acheteur_ctx

def creer_document(buffer, titre, sujet):
    doc = SimpleDocTemplate(
        buffer, pagesize=A4,
        topMargin=2.6 * cm, bottomMargin=1.5 * cm,
        leftMargin=1.5 * cm, rightMargin=1.5 * cm,
    )
    doc.title = titre
    doc.subject = sujet
    doc.author = "AFG Bank"
    return doc


def get_styles():
    base = getSampleStyleSheet()
    return {
        "titre": ParagraphStyle("TitreDoc", parent=base["Title"],
                                fontSize=15, alignment=TA_CENTER, leading=18),
        "label": ParagraphStyle("Label", parent=base["Normal"],
                                fontSize=10, alignment=TA_CENTER),
    }


def dessiner_page(canvas_obj, doc_obj):
    """Logo + numéro de page, réutilisable pour tous les PDF."""
    if os.path.exists(LOGO_PATH):
        w, h = 2.8 * cm, 1.7 * cm
        x = doc_obj.pagesize[0] - doc_obj.rightMargin - w
        y = doc_obj.pagesize[1] - 2.2 * cm
        canvas_obj.drawImage(LOGO_PATH, x, y, width=w, height=h,
                             preserveAspectRatio=True, mask="auto")

    canvas_obj.saveState()
    canvas_obj.setFont("Helvetica", 8)
    canvas_obj.drawCentredString(doc_obj.pagesize[0] / 2, 1 * cm,
                                 f"Page {canvas_obj.getPageNumber()}")
    canvas_obj.restoreState()


def generer_pdf_actionnaires(titre,banque, portefeuilles):
    buffer = BytesIO()
    doc = creer_document(
        buffer,
        titre=f"Liste des actionnaires de {titre.libelle}",
        sujet=f"Liste des actionnaires de {titre.libelle}",
    )
    styles = get_styles()

    story = [
        Paragraph(f"LISTE DES ACTIONNAIRES  {titre.libelle} - {banque.sigle or banque.libelle}", styles["titre"]),
        Spacer(1, 0.4 * cm),
        Paragraph(
            f"EN DATE DU :&nbsp;&nbsp;&nbsp;"
            f"{timezone.localtime().strftime('%d/%m/%Y %H:%M:%S')}",
            styles["label"],
        ),
        Spacer(1, 0.2 * cm),
        Paragraph(f"VALEUR :&nbsp;&nbsp;<b>{titre.libelle.upper()}</b>", styles["label"]),
        Spacer(1, 0.5 * cm),
    ]

    data = [["Ordre", "Qualité", "Noms ou Raison sociale", "Prénoms", "Nb Actions"]]
    total = 0
    for i, p in enumerate(portefeuilles.iterator(chunk_size=2000), start=1):
        nb = p["nb_titre"]
        total += nb
        data.append([
            str(i),
            p["client__qualite__libelle"] or "",
            p["client__nom_client"] or "",
            p["client__prenom_client"] or "",
            formater_nombre(nb),
        ])
    data.append(["", "", "", "TOTAL :", formater_nombre(total)])

    table = Table(data, colWidths=[1.5*cm, 2.8*cm, 6.5*cm, 5*cm, 2.7*cm], repeatRows=1)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#f2f2f2")),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.black),
        ("ALIGN", (0, 0), (0, -1), "CENTER"),
        ("ALIGN", (4, 0), (4, -1), "RIGHT"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(table)

    doc.build(story, onFirstPage=dessiner_page, onLaterPages=dessiner_page)
    return buffer.getvalue()



