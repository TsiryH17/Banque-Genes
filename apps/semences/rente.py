"""Cultures de rente : ce qu'on a en stock, et ce qui s'est vendu.

Cacao, vanille, café, girofle, poivre. Pas de pré-base, pas de rangs : la
récolte arrive au magasin telle quelle, et la question n'est plus « combien
semer » mais « qu'est-ce qu'il reste, et à quel rythme ça part ».

Deux chiffres pilotent la décision commerciale, et ils vont ensemble : le
stock disponible et le rythme des ventes. Un stock de deux tonnes n'est un
problème que si rien ne bouge, et une rupture n'est une urgence que si la
demande suit. Les deux se lisent donc sur la même ligne, par produit.

Le détail des transactions est servi dans la même réponse : une liste de
chiffres sans les lignes qui les composent ne se vérifie pas.
"""
from datetime import timedelta
from decimal import Decimal

from django.db.models import Count, Sum
from django.utils import timezone

from apps.referentiels.models import Filiere
from apps.ventes.models import Commande, LigneCommande, Paiement, Produit

# Une commande annulée n'est pas une vente. Une commande en attente de
# paiement en est une qui peut encore échouer : elle compte dans le chiffre
# d'affaires engagé, pas dans l'encaissé. La distinction est le fond du
# suivi — confondre les deux, c'est annoncer un résultat qu'on n'a pas.
STATUTS_VENDUS = [statut for statut, _ in Commande.Statut.choices
                  if statut != Commande.Statut.ANNULEE]

PERIODE_PAR_DEFAUT_JOURS = 90


def bornes(depuis=None, jusqu_a=None):
    """Période de lecture, trois mois par défaut.

    Trois mois plutôt qu'un : sur des produits qui se vendent par lots
    irréguliers, un mois creux ne dit rien.
    """
    fin = jusqu_a or timezone.localdate()
    debut = depuis or (fin - timedelta(days=PERIODE_PAR_DEFAUT_JOURS))
    return debut, fin


def lignes_de_la_periode(filiere=None, depuis=None, jusqu_a=None):
    lignes = (LigneCommande.objects
              .filter(commande__statut__in=STATUTS_VENDUS)
              .select_related("commande__client", "produit__lot",
                              "produit__accession__taxon"))
    debut, fin = bornes(depuis, jusqu_a)
    lignes = lignes.filter(commande__cree_le__date__gte=debut,
                           commande__cree_le__date__lte=fin)
    if filiere:
        lignes = lignes.filter(produit__accession__taxon__filiere=filiere)
    return lignes


def produits_de_la_filiere(filiere=None):
    produits = Produit.objects.select_related(
        "lot", "accession__taxon", "site_retrait")
    if filiere:
        produits = produits.filter(accession__taxon__filiere=filiere)
    return produits


def _quantite_vendue(ligne):
    """Ce que la ligne a réellement retiré du stock, dans l'unité du lot."""
    return ligne.quantite_consommee


def suivi(filiere=Filiere.RENTE, depuis=None, jusqu_a=None):
    """Stock, ventes et transactions sur une période, produit par produit."""
    debut, fin = bornes(depuis, jusqu_a)
    lignes = list(lignes_de_la_periode(filiere, debut, fin))

    # Agrégation en Python plutôt qu'en SQL : la quantité vendue dépend du
    # mode d'achat (au poids ou au conditionnement), ce qui est une règle du
    # modèle et non une colonne. La dupliquer en SQL, c'est se préparer deux
    # vérités qui divergeront.
    par_produit = {}
    for ligne in lignes:
        entree = par_produit.setdefault(ligne.produit_id, {
            "quantite": Decimal("0"), "montant": Decimal("0"),
            "commandes": set(), "derniere": None,
        })
        entree["quantite"] += _quantite_vendue(ligne)
        entree["montant"] += ligne.montant
        entree["commandes"].add(ligne.commande_id)
        date = ligne.commande.cree_le
        if entree["derniere"] is None or date > entree["derniere"]:
            entree["derniere"] = date

    produits = []
    for produit in produits_de_la_filiere(filiere).order_by("nom"):
        vendu = par_produit.get(produit.pk)
        lot = produit.lot
        produits.append({
            "id": produit.pk,
            "nom": produit.nom,
            "categorie": produit.get_categorie_display(),
            "conditionnement": produit.conditionnement,
            "accession": produit.accession_id,
            "accession_numero": produit.accession.numero if produit.accession_id else None,
            "espece": (produit.accession.taxon.nom_commun
                       if produit.accession_id and produit.accession.taxon_id else None),
            "publie": produit.publie,
            "precommande": produit.precommande,
            "prix": str(produit.prix),
            "prix_kilo": str(produit.prix_kilo) if produit.prix_kilo is not None else None,
            "vente_au_poids": produit.vente_au_poids,
            "lot_code": lot.code if lot else None,
            "stock": str(lot.quantite) if lot else None,
            "unite": lot.get_unite_display() if lot else None,
            "unites_vendables": produit.stock_disponible,
            "en_stock": produit.en_stock,
            "site": produit.site_retrait.nom if produit.site_retrait_id else None,
            "quantite_vendue": str(vendu["quantite"]) if vendu else "0",
            "chiffre_affaires": str(vendu["montant"]) if vendu else "0",
            "commandes": len(vendu["commandes"]) if vendu else 0,
            "derniere_vente": vendu["derniere"] if vendu else None,
        })

    # Encaissé : ce qui est confirmé, et rien d'autre.
    encaisse = (Paiement.objects
                .filter(statut=Paiement.Statut.CONFIRME,
                        commande__in={ligne.commande_id for ligne in lignes})
                .aggregate(total=Sum("montant"))["total"] or Decimal("0"))
    engage = sum((ligne.montant for ligne in lignes), Decimal("0"))

    return {
        "periode": {"depuis": debut.isoformat(), "jusqu_a": fin.isoformat()},
        "filiere": filiere or "",
        "totaux": {
            "produits": len(produits),
            "produits_publies": sum(1 for p in produits if p["publie"]),
            "ruptures": sum(1 for p in produits if p["publie"] and not p["en_stock"]),
            "commandes": len({ligne.commande_id for ligne in lignes}),
            "chiffre_affaires": str(engage),
            "encaisse": str(encaisse),
            "reste_a_encaisser": str(engage - encaisse),
        },
        "produits": produits,
        "transactions": transactions(lignes),
    }


def transactions(lignes, limite=80):
    """Le détail ligne à ligne, le plus récent d'abord.

    On montre le statut de la commande et celui du paiement côte à côte :
    « livrée » ne veut pas dire « payée », et c'est précisément l'écart que le
    suivi doit faire voir.
    """
    lignes = sorted(lignes, key=lambda ligne: ligne.commande.cree_le, reverse=True)
    resultats = []
    for ligne in lignes[:limite]:
        commande = ligne.commande
        paiement = commande.paiements.order_by("-date").first()
        resultats.append({
            "id": ligne.pk,
            "date": commande.cree_le,
            "commande": commande.pk,
            "commande_numero": commande.numero,
            "client": (commande.client.nom if commande.client_id else "—"),
            "produit": ligne.produit.nom,
            "produit_id": ligne.produit_id,
            "au_poids": ligne.au_poids,
            "conditionnement": ligne.produit.conditionnement,
            "quantite": ligne.quantite,
            "grammes": ligne.grammes,
            "quantite_consommee": str(ligne.quantite_consommee),
            "unite": (ligne.produit.lot.get_unite_display()
                      if ligne.produit.lot_id else None),
            "montant": str(ligne.montant),
            "statut_commande": commande.get_statut_display(),
            "statut_code": commande.statut,
            "paiement": paiement.get_statut_display() if paiement else "Aucun",
            "paiement_code": paiement.statut if paiement else None,
            "mode_paiement": paiement.get_mode_display() if paiement else None,
        })
    return resultats
