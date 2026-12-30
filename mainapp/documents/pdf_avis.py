import os
from django.conf import settings
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm

from reportlab.pdfgen import canvas
from reportlab.lib import colors

from mainapp.services import fmt_montant, fmt_pct

LOGO_PATH = os.path.join(settings.BASE_DIR, "static", "mainapp/logos", "logo_AFG_Bank.png")
LOGO_PATH_SEEG = os.path.join(settings.BASE_DIR, "static", "mainapp/logos", "logo_SEEG.png")

def draw_avis_block(c: canvas.Canvas, ctx: dict, page_width, top_y, block_height):

    margin_left = 12 * mm   # ↓ réduit de 18 à 12 mm : tableaux plus larges
    margin_right = 12 * mm  # ↓ réduit de 18 à 12 mm
    content_width = page_width - margin_left - margin_right

    def Y(offset_mm):
        """Convertit un offset (mm, positif vers le bas) depuis le haut du bloc en coordonnée absolue."""
        return top_y - offset_mm * mm

    # --- Logo (à droite) ---
    logo_w, logo_h = 30 * mm, 14 * mm
    logo_x = page_width - margin_right - logo_w
    logo_y = Y(1) - logo_h
    try:
        c.drawImage(
            LOGO_PATH,
            logo_x, logo_y,
            width=logo_w, height=logo_h,
            preserveAspectRatio=True,
            anchor="n",
            mask="auto",
        )
    except Exception:
        c.setFillColor(colors.HexColor("#E0302D"))
        c.setFont("Helvetica-Bold", 13)
        c.drawRightString(page_width - margin_right, Y(5), "AFG")
        c.setFillColor(colors.black)
        c.setFont("Helvetica-Bold", 7.5)
        c.drawRightString(page_width - margin_right, Y(8.5), "BANK")
        c.setFont("Helvetica-Oblique", 5.5)
        c.drawRightString(page_width - margin_right, Y(11.5), "Atlantic Group")

    # --- Titre encadré (centré) ---
    box_w, box_h = 62 * mm, 8 * mm
    box_x = (page_width - box_w) / 2
    box_y = Y(9)
    c.rect(box_x, box_y, box_w, box_h)
    c.setFont("Helvetica-Bold", 10)
    c.drawCentredString(box_x + box_w / 2, box_y + box_h / 2 - 3, "AVIS DE TRANSACTION")

    # --- Sous-titre ---
    c.setFont("Helvetica-Bold", 9)
    c.drawCentredString(page_width / 2, Y(15), ctx["operation_label"])

    # --- Bloc date (gauche) / identité client (droite) ---
    col2_x = margin_left + 88 * mm

    c.setFont("Helvetica", 7.5)
    c.drawString(margin_left, Y(20.5), f"Libreville, le :  {ctx['date']}")

    cy = 20.5
    c.setFont("Helvetica", 7.5)
    for line in ctx["client_lines"]:
        c.drawString(col2_x, Y(cy), line)
        cy += 3.6
    client_block_end = cy

    # --- Texte d'intro ---
    verbe = "au CREDIT" if ctx["sens"] == "CREDIT" else "au DEBIT"
    intro_lines = [
        "Nous avons l'honneur de vous faire connaître que nous",
        f"inscrivons {verbe} de votre compte le montant de",
        "l'opération ci-dessous exécutée ce jour selon vos instructions.",
    ]
    c.setFont("Helvetica", 6.8)
    iy = 26
    for line in intro_lines:
        c.drawString(margin_left, Y(iy), line)
        iy += 3.1

    # --- Numéro de client / compte ---
    c.setFont("Helvetica", 7.5)
    c.drawString(margin_left, Y(38), "Numéro de client")
    c.setFont("Helvetica-Bold", 7.5)
    c.drawString(margin_left, Y(41.5), ctx["numero_client"])

    c.setFont("Helvetica", 7.5)
    c.drawString(margin_left, Y(46.5), "Numéro de compte")
    c.setFont("Helvetica-Bold", 7.5)
    c.drawString(margin_left, Y(50), ctx["numero_compte"])

    # --- Tableau principal ---
    table_x = col2_x
    table_w = (page_width - margin_right) - col2_x
    col1_w = table_w * 0.42
    col2_w = table_w * 0.28
    col3_w = table_w * 0.30

    row_h = 4.3  # mm

    def hline(off_mm, x0, x1):
        c.line(x0, Y(off_mm), x1, Y(off_mm))

    def row(off_top_mm, h_mm, label, col2, col3, bold=False):
        y_text = Y(off_top_mm + h_mm - 1.6)
        c.setFont("Helvetica-Bold" if bold else "Helvetica", 7.5)
        c.drawString(table_x + 1.5 * mm, y_text, label)
        if col2 is not None:
            c.drawCentredString(table_x + col1_w + col2_w / 2, y_text, col2)
        if col3 is not None:
            c.drawRightString(table_x + col1_w + col2_w + col3_w - 1.5 * mm, y_text, col3)

    t = client_block_end + 1.5

    headA_w = table_w * 0.40
    headB_w = table_w * 0.28
    headC_w = table_w * 0.32

    head_top = t
    head_bottom = t + 2 * row_h

    c.setFont("Helvetica-Bold", 6)
    c.drawCentredString(table_x + headA_w / 2, Y(t + row_h - 1.6), "Montant de l'opération")
    c.drawCentredString(table_x + headA_w + headB_w / 2, Y(t + row_h - 1.6), "Nombre d'actions")
    c.drawCentredString(table_x + headA_w + headB_w + headC_w / 2, Y(t + row_h - 1.6), "Total")
    t += row_h

    c.setFont("Helvetica-Bold", 7.5)
    c.drawCentredString(table_x + headA_w / 2, Y(t + row_h - 1.6),
                         fmt_montant(ctx["montant_operation"]).replace(" FCFA", ""))
    c.drawCentredString(table_x + headA_w + headB_w / 2, Y(t + row_h - 1.6), str(ctx["nb_actions"]))
    c.drawCentredString(table_x + headA_w + headB_w + headC_w / 2, Y(t + row_h - 1.6), fmt_montant(ctx["total"]))
    t += row_h + 1.5

    c.rect(table_x, Y(head_bottom), table_w, (head_bottom - head_top) * mm)
    hline(head_top + row_h, table_x, table_x + table_w)
    c.line(table_x + headA_w, Y(head_bottom), table_x + headA_w, Y(head_top))
    c.line(table_x + headA_w + headB_w, Y(head_bottom), table_x + headA_w + headB_w, Y(head_top))

    box_top = t
    lines = [
        ("Commission AFG BANK HT", fmt_pct(ctx["commission_ht_pct"]), fmt_montant(ctx["commission_ht"]), False),
        ("TVA", fmt_pct(ctx["tva_pct"]), fmt_montant(ctx["tva"]), False),
        ("CSS", fmt_pct(ctx["css_pct"]), fmt_montant(ctx["css"]), False),
        ("Commission AFG BANK TTC", "", fmt_montant(ctx["commission_ttc"]), True),
    ]
    for label, pct, montant, bold in lines:
        row(t, row_h, label, pct, montant, bold=bold)
        t += row_h
    box_bottom = t
    c.rect(table_x, Y(box_bottom), table_w, (box_bottom - box_top) * mm)

    t += 1.5

    # --- Bloc plus-value / IRCM ---
    box2_top = t
    if ctx.get("plus_value_pct") is not None:
        row(t, row_h, "Plus value de cession", str(ctx["plus_value_nb"]), fmt_montant(ctx["plus_value_montant"]))
        t += row_h
        row(t, row_h, "IRCM", fmt_pct(ctx["ircm_pct"]), fmt_montant(ctx["ircm_montant"]), bold=True)
        t += row_h
    else:
        t += row_h * 2
    box2_bottom = t
    c.rect(table_x, Y(box2_bottom), table_w, (box2_bottom - box2_top) * mm)

    t += 1.5

    row_h_final = 5.5
    row(t, row_h_final, ctx["label_final"], None, fmt_montant(ctx["montant_final"]), bold=True)
    c.rect(table_x, Y(t + row_h_final), table_w, row_h_final * mm)
    t += row_h_final

    gap_after_table = 50
    footer_height = 8

    footer_top_offset = t + gap_after_table
    footer_bottom_offset = footer_top_offset + footer_height

    c.rect(margin_left, Y(footer_bottom_offset), content_width, footer_height * mm)
    c.setFont("Helvetica", 6)
    c.drawCentredString(
        page_width / 2, Y(footer_top_offset + 3),
        "Ce document a été établi par le service titres de AFG BANK et ne nécessite pas de signature.",
    )
    c.drawCentredString(
        page_width / 2, Y(footer_top_offset + 6),
        "Toute réclamation devra être effectuée dans un délai de 5 jours ouvrés à compter de la réception du présent document.",
    )

    separator_offset = block_height / mm
    c.setDash(2, 2)
    c.line(margin_left, Y(separator_offset), page_width - margin_right, Y(separator_offset))
    c.setDash()

def draw_avis_page(c: canvas.Canvas, ctx: dict, page_width, page_height):

    margin_top = 8 * mm
    margin_bottom = 8 * mm
    usable_height = page_height - margin_top - margin_bottom
    block_height = usable_height / 2

    # Copie du haut
    draw_avis_block(c, ctx, page_width, page_height - margin_top, block_height)
    # Copie du bas
    draw_avis_block(c, ctx, page_width, page_height - margin_top - block_height, block_height)

def generate_avis_pdf(vendeur_ctx: dict, acheteur_ctx: dict, output_path: str):

    page_width, page_height = A4
    c = canvas.Canvas(output_path, pagesize=A4)
    c.setTitle("Avis de transaction")

    draw_avis_page(c, vendeur_ctx, page_width, page_height)
    c.showPage()

    draw_avis_page(c, acheteur_ctx, page_width, page_height)
    c.showPage()

    c.save()
    return output_path