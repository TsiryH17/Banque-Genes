"""Facture et reçu d'une commande, en PDF."""
from io import BytesIO

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas

VERT = HexColor("#0F4C3A")
AMBRE = HexColor("#B5801A")
GRIS = HexColor("#5A5F55")
NOIR = HexColor("#1B1F1C")
LARGEUR, HAUTEUR = A4


def _ariary(montant):
    return f"{montant:,.0f} Ar".replace(",", " ")


def facture_commande(commande):
    """Rend la facture. Elle porte la mention « acquittée » seulement si tout
    a été encaissé : on n'écrit pas un reçu pour un paiement qui n'existe pas."""
    tampon = BytesIO()
    page = canvas.Canvas(tampon, pagesize=A4)
    marge = 20 * mm
    y = HAUTEUR - 25 * mm

    # --- En-tête ------------------------------------------------------------
    page.setFillColor(VERT)
    page.rect(marge, y - 4 * mm, 12 * mm, 12 * mm, fill=1, stroke=0)
    page.setFillColor(HexColor("#FFA73C"))
    page.setFont("Helvetica-Bold", 16)
    page.drawString(marge + 3.2 * mm, y - 0.5 * mm, "F")

    page.setFillColor(NOIR)
    page.setFont("Helvetica-Bold", 15)
    page.drawString(marge + 16 * mm, y + 3 * mm, "FOFIFA")
    page.setFillColor(GRIS)
    page.setFont("Helvetica", 8)
    page.drawString(marge + 16 * mm, y - 1 * mm,
                    "Centre national de la recherche appliquée au développement rural")
    page.drawString(marge + 16 * mm, y - 5 * mm, "Banque de gènes — vente de semences")

    page.setFillColor(VERT)
    page.setFont("Helvetica-Bold", 20)
    page.drawRightString(LARGEUR - marge, y + 3 * mm, "FACTURE")
    page.setFillColor(NOIR)
    page.setFont("Courier-Bold", 12)
    page.drawRightString(LARGEUR - marge, y - 4 * mm, commande.numero)

    y -= 18 * mm
    page.setStrokeColor(VERT)
    page.setLineWidth(1.2)
    page.line(marge, y, LARGEUR - marge, y)

    # --- Client et livraison ------------------------------------------------
    y -= 10 * mm
    page.setFillColor(GRIS)
    page.setFont("Helvetica", 7.5)
    page.drawString(marge, y, "CLIENT")
    page.drawString(LARGEUR / 2, y, "RETRAIT")

    y -= 5 * mm
    page.setFillColor(NOIR)
    page.setFont("Helvetica-Bold", 10)
    page.drawString(marge, y, commande.client.nom)
    page.drawString(LARGEUR / 2, y, commande.get_mode_retrait_display())

    page.setFont("Helvetica", 9)
    gauche, droite = y - 5 * mm, y - 5 * mm
    for ligne in [commande.client.telephone, commande.client.email,
                  commande.client.region, commande.client.get_type_display()]:
        if ligne:
            page.drawString(marge, gauche, str(ligne))
            gauche -= 4.5 * mm
    for ligne in [commande.site_retrait.nom if commande.site_retrait else "",
                  commande.adresse_livraison,
                  commande.zone_livraison.nom if commande.zone_livraison else "",
                  f"Commande du {commande.date:%d/%m/%Y}"]:
        if ligne:
            page.drawString(LARGEUR / 2, droite, str(ligne))
            droite -= 4.5 * mm

    # --- Lignes -------------------------------------------------------------
    y = min(gauche, droite) - 8 * mm
    page.setFillColor(VERT)
    page.rect(marge, y - 1 * mm, LARGEUR - 2 * marge, 7 * mm, fill=1, stroke=0)
    page.setFillColor(HexColor("#FFFFFF"))
    page.setFont("Helvetica-Bold", 8)
    page.drawString(marge + 3 * mm, y + 1.2 * mm, "DÉSIGNATION")
    page.drawRightString(LARGEUR - marge - 62 * mm, y + 1.2 * mm, "QTÉ")
    page.drawRightString(LARGEUR - marge - 33 * mm, y + 1.2 * mm, "PRIX UNIT.")
    page.drawRightString(LARGEUR - marge - 3 * mm, y + 1.2 * mm, "MONTANT")

    y -= 9 * mm
    page.setFont("Helvetica", 9)
    for ligne in commande.lignes.select_related("produit__accession"):
        page.setFillColor(NOIR)
        page.drawString(marge + 3 * mm, y, ligne.produit.nom[:46])
        page.drawRightString(LARGEUR - marge - 62 * mm, y, str(ligne.quantite))
        page.drawRightString(LARGEUR - marge - 33 * mm, y, _ariary(ligne.prix_unitaire))
        page.drawRightString(LARGEUR - marge - 3 * mm, y, _ariary(ligne.montant))

        page.setFillColor(GRIS)
        page.setFont("Helvetica", 7)
        detail = ligne.produit.conditionnement
        if ligne.produit.accession_id:
            detail += f" · accession {ligne.produit.accession.numero}"
        page.drawString(marge + 3 * mm, y - 3.6 * mm, detail)
        page.setFont("Helvetica", 9)

        y -= 10 * mm
        page.setStrokeColor(HexColor("#E1E6E2"))
        page.setLineWidth(0.5)
        page.line(marge, y + 3 * mm, LARGEUR - marge, y + 3 * mm)

    # --- Totaux -------------------------------------------------------------
    y -= 4 * mm
    for libelle, montant, gras in [
        ("Sous-total", commande.sous_total, False),
        ("Livraison", commande.frais_livraison, False),
        ("TOTAL", commande.total, True),
    ]:
        if libelle == "Livraison" and not commande.frais_livraison:
            continue
        page.setFillColor(NOIR if gras else GRIS)
        page.setFont("Helvetica-Bold" if gras else "Helvetica", 12 if gras else 9)
        page.drawRightString(LARGEUR - marge - 33 * mm, y, libelle)
        page.drawRightString(LARGEUR - marge - 3 * mm, y, _ariary(montant))
        y -= 7 * mm

    # --- Paiement -----------------------------------------------------------
    y -= 4 * mm
    acquitte = commande.montant_paye >= commande.total
    page.setFillColor(VERT if acquitte else AMBRE)
    page.setFont("Helvetica-Bold", 10)
    page.drawString(marge, y, "FACTURE ACQUITTÉE" if acquitte
                    else f"RESTE À PAYER : {_ariary(commande.total - commande.montant_paye)}")

    y -= 6 * mm
    page.setFillColor(GRIS)
    page.setFont("Helvetica", 8)
    for paiement in commande.paiements.all():
        etat = paiement.get_statut_display().lower()
        reference = f" · réf. {paiement.reference}" if paiement.reference else ""
        page.drawString(marge, y, f"{paiement.get_mode_display()} — "
                                  f"{_ariary(paiement.montant)} ({etat}){reference}")
        y -= 4.5 * mm

    # --- Pied ---------------------------------------------------------------
    page.setFillColor(GRIS)
    page.setFont("Helvetica", 7)
    page.drawString(marge, 18 * mm,
                    "FOFIFA — sous tutelle du MiASA et du MESupReS. Document émis "
                    "par la plateforme de la banque de gènes.")
    page.drawString(marge, 14 * mm,
                    f"État de la commande au {commande.modifie_le:%d/%m/%Y} : "
                    f"{commande.get_statut_display()}.")

    page.showPage()
    page.save()
    tampon.seek(0)
    return tampon
