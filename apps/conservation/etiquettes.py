"""Étiquettes imprimables pour les boîtes et les lots.

Une étiquette porte un QR code lisible au téléphone, le numéro d'accession en
gros, et de quoi reconnaître le matériel sans ouvrir la base.
"""
from io import BytesIO

import qrcode
from reportlab.lib.colors import HexColor
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas

LARGEUR, HAUTEUR = 90 * mm, 55 * mm
VERT = HexColor("#0F4C3A")
GRIS = HexColor("#5A5F55")


def _qr(texte):
    code = qrcode.QRCode(version=None, box_size=10, border=0,
                         error_correction=qrcode.constants.ERROR_CORRECT_M)
    code.add_data(texte)
    code.make(fit=True)
    image = code.make_image(fill_color="black", back_color="white")
    tampon = BytesIO()
    image.save(tampon, format="PNG")
    tampon.seek(0)
    return ImageReader(tampon)


def _tronquer(texte, limite):
    texte = texte or ""
    return texte if len(texte) <= limite else texte[: limite - 1] + "…"


def etiquette_accession(accession, lots=(), copies=1):
    """Rend un PDF d'une ou plusieurs étiquettes identiques."""
    tampon = BytesIO()
    feuille = canvas.Canvas(tampon, pagesize=(LARGEUR, HAUTEUR))

    for _ in range(max(1, int(copies))):
        feuille.setStrokeColor(VERT)
        feuille.setLineWidth(1)
        feuille.rect(3 * mm, 3 * mm, LARGEUR - 6 * mm, HAUTEUR - 6 * mm)

        feuille.drawImage(_qr(accession.numero), LARGEUR - 30 * mm, HAUTEUR - 31 * mm,
                          width=25 * mm, height=25 * mm)

        feuille.setFillColor(GRIS)
        feuille.setFont("Helvetica", 6)
        feuille.drawString(7 * mm, HAUTEUR - 11 * mm, "FOFIFA — BANQUE DE GÈNES")

        feuille.setFillColor(VERT)
        feuille.setFont("Courier-Bold", 16)
        feuille.drawString(7 * mm, HAUTEUR - 19 * mm, accession.numero)

        feuille.setFillColor(HexColor("#1B1F1C"))
        feuille.setFont("Helvetica-Bold", 9)
        feuille.drawString(7 * mm, HAUTEUR - 26 * mm,
                           _tronquer(accession.nom_accession or str(accession.taxon), 28))
        feuille.setFont("Helvetica-Oblique", 7.5)
        feuille.drawString(7 * mm, HAUTEUR - 31 * mm, _tronquer(str(accession.taxon), 34))

        feuille.setFillColor(GRIS)
        feuille.setFont("Helvetica", 7)
        ligne = HAUTEUR - 38 * mm
        feuille.drawString(7 * mm, ligne,
                           _tronquer(f"{accession.get_domaine_display()} · "
                                     f"{accession.site_detenteur.code}", 44))
        for lot in list(lots)[:2]:
            ligne -= 4 * mm
            quantite = f"{lot.quantite:.0f} {lot.get_unite_display()}"
            feuille.drawString(7 * mm, ligne,
                               _tronquer(f"{lot.code} · {lot.emplacement.chemin()} · {quantite}", 50))

        feuille.setFont("Helvetica", 5.5)
        feuille.drawString(7 * mm, 6 * mm,
                           f"Conservation : {accession.get_type_conservation_display()}")
        feuille.showPage()

    feuille.save()
    tampon.seek(0)
    return tampon
