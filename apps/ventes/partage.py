"""Page d'aperçu pour le partage d'un produit.

Le site public est une application React : les robots de Facebook et de
WhatsApp ne l'exécutent pas, et ne verraient qu'une page vide. Cette vue rend
une page minuscule, servie par Django, qui porte les balises Open Graph et
renvoie aussitôt le visiteur humain vers la boutique.

C'est le seul moyen honnête d'avoir un aperçu correct sans réécrire le site
en rendu serveur.
"""
from django.http import Http404, HttpResponse
from django.utils.html import escape

from apps.ventes.models import Produit

GABARIT = """<!doctype html>
<html lang="fr">
<head>
<meta charset="utf-8">
<title>{titre}</title>
<meta name="description" content="{description}">
<meta property="og:type" content="product">
<meta property="og:site_name" content="Banque de gènes FOFIFA">
<meta property="og:title" content="{titre}">
<meta property="og:description" content="{description}">
<meta property="og:url" content="{url}">
{image}
<meta name="twitter:card" content="summary_large_image">
<link rel="canonical" href="{destination}">
<meta http-equiv="refresh" content="0; url={destination}">
<script>window.location.replace({destination_js});</script>
</head>
<body>
<p>Redirection vers <a href="{destination}">{titre}</a>…</p>
</body>
</html>
"""


def apercu_produit(requete, produit_id):
    produit = Produit.objects.filter(pk=produit_id, publie=True).select_related(
        "accession__taxon").first()
    if not produit:
        raise Http404("Produit introuvable ou non publié.")

    morceaux = [produit.conditionnement, f"{produit.prix:,.0f} Ar".replace(",", " ")]
    accession = produit.accession
    if accession and accession.cycle_jours:
        morceaux.append(f"cycle {accession.cycle_jours} jours")
    if accession and accession.rendement:
        morceaux.append(accession.rendement)
    if not accession or not accession.fiche_renseignee:
        morceaux.append("semence issue de la recherche du FOFIFA")

    destination = requete.build_absolute_uri(f"/boutique?produit={produit.pk}")
    image = ""
    if produit.photo:
        image = (f'<meta property="og:image" content='
                 f'"{escape(requete.build_absolute_uri(produit.photo.url))}">')

    return HttpResponse(GABARIT.format(
        titre=escape(produit.nom),
        description=escape(" · ".join(morceaux)),
        url=escape(requete.build_absolute_uri()),
        destination=escape(destination),
        destination_js=f'"{escape(destination)}"',
        image=image,
    ))
