"""Indicateurs annuels de la collection de semences.

Pensé pour les rapports : conservation, distribution et ventes d'une année,
dans des chiffres qu'on peut recopier tels quels sans rien ressaisir.
"""
from decimal import Decimal

from django.db.models import Avg, Count, F, Q, Sum
from django.utils import timezone

from apps.conservation.models import Accession, Lot, Regeneration, TestViabilite
from apps.core.models import Domaine
from apps.distribution.models import Demande, LigneDemande
from apps.ventes.models import Client, Commande, LigneCommande, Paiement

MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet",
        "août", "septembre", "octobre", "novembre", "décembre"]


def _perimetre(qs, utilisateur, champ_site, champ_domaine):
    if utilisateur is None or utilisateur.voit_tout:
        return qs
    if utilisateur.domaines:
        qs = qs.filter(**{f"{champ_domaine}__in": utilisateur.domaines})
    sites = list(utilisateur.sites.values_list("pk", flat=True))
    if sites:
        qs = qs.filter(**{f"{champ_site}__in": sites})
    return qs


def _somme(qs, champ):
    return qs.aggregate(total=Sum(champ))["total"] or 0


def statistiques(annee=None, utilisateur=None):
    annee = int(annee or timezone.localdate().year)

    accessions = _perimetre(Accession.objects.all(), utilisateur,
                            "site_detenteur", "domaine")
    lots = _perimetre(Lot.objects.all(), utilisateur,
                      "emplacement__site", "accession__domaine")
    actives = accessions.filter(statut=Accession.Statut.ACTIVE)

    # -- Conservation --------------------------------------------------------
    par_domaine = []
    for code, libelle in Domaine.choices:
        du_domaine = actives.filter(domaine=code)
        par_domaine.append({
            "domaine": code, "libelle": libelle,
            "accessions": du_domaine.count(),
            "nouvelles": du_domaine.filter(cree_le__year=annee).count(),
            "publiees": du_domaine.filter(visible_catalogue=True).count(),
            "lots": lots.filter(accession__domaine=code).count(),
        })

    tests = TestViabilite.objects.filter(date__year=annee)
    tests = _perimetre(tests, utilisateur, "lot__emplacement__site",
                       "lot__accession__domaine")
    bloques = [lot for lot in lots.select_related("accession") if lot.bloque]

    conservation = {
        "accessions_actives": actives.count(),
        "accessions_nouvelles": actives.filter(cree_le__year=annee).count(),
        "accessions_publiees": actives.filter(visible_catalogue=True).count(),
        "accessions_historiques": accessions.filter(
            statut=Accession.Statut.HISTORIQUE).count(),
        "lots": lots.count(),
        "lots_bloques": len(bloques),
        "tests_realises": tests.count(),
        "taux_moyen": round(tests.aggregate(m=Avg("taux_germination"))["m"] or 0, 1),
        "regenerations_terminees": _perimetre(
            Regeneration.objects.filter(statut=Regeneration.Statut.TERMINEE,
                                        date_recolte__year=annee),
            utilisateur, "lot_source__emplacement__site",
            "lot_source__accession__domaine").count(),
        "par_domaine": par_domaine,
    }

    # -- Distribution --------------------------------------------------------
    demandes = Demande.objects.filter(date_depot__year=annee)
    servies = LigneDemande.objects.filter(demande__date_depot__year=annee,
                                          quantite_servie__gt=0)
    distribution = {
        "demandes_deposees": demandes.count(),
        "demandes_acceptees": demandes.filter(statut=Demande.Statut.ACCEPTEE).count(),
        "demandes_refusees": demandes.filter(statut=Demande.Statut.REFUSEE).count(),
        "accessions_servies": servies.values("accession").distinct().count(),
        "par_accord": [
            {"accord": code, "libelle": libelle,
             "demandes": demandes.filter(type_accord=code).count()}
            for code, libelle in Demande.Accord.choices
        ],
        "pays": list(demandes.exclude(pays="")
                     .values("pays").annotate(n=Count("pk")).order_by("-n")[:10]),
    }

    # -- Ventes --------------------------------------------------------------
    commandes = Commande.objects.filter(date__year=annee).exclude(
        statut=Commande.Statut.ANNULEE)
    lignes = LigneCommande.objects.filter(commande__in=commandes)
    chiffre = sum((l.quantite * l.prix_unitaire for l in lignes), Decimal("0"))
    encaisse = _somme(Paiement.objects.filter(commande__in=commandes,
                                              statut=Paiement.Statut.CONFIRME),
                      "montant")

    par_mois = []
    for i, nom in enumerate(MOIS, start=1):
        du_mois = commandes.filter(date__month=i)
        montant = sum((l.quantite * l.prix_unitaire
                       for l in LigneCommande.objects.filter(commande__in=du_mois)),
                      Decimal("0"))
        par_mois.append({"mois": nom, "commandes": du_mois.count(),
                         "montant": montant})

    ventes = {
        "commandes": commandes.count(),
        "commandes_livrees": commandes.filter(
            statut__in=[Commande.Statut.PRETE, Commande.Statut.RETIREE]).count(),
        "chiffre_affaires": chiffre,
        "encaisse": encaisse,
        "reste_a_encaisser": chiffre - encaisse,
        "clients": commandes.values("client").distinct().count(),
        "par_type_client": [
            {"type": code, "libelle": libelle,
             "commandes": commandes.filter(client__type=code).count()}
            for code, libelle in Client.Type.choices
        ],
        "par_domaine": [
            {"domaine": code, "libelle": libelle,
             "unites": lignes.filter(produit__domaine=code).aggregate(
                 n=Sum("quantite"))["n"] or 0}
            for code, libelle in Domaine.choices
        ],
        "par_mois": par_mois,
    }

    return {"annee": annee, "conservation": conservation,
            "distribution": distribution, "ventes": ventes}


def annees_disponibles():
    """Années où il s'est passé quelque chose, la plus récente d'abord."""
    annees = set()
    for qs, champ in ((Accession.objects.all(), "cree_le"),
                      (Commande.objects.all(), "date"),
                      (Demande.objects.all(), "date_depot"),
                      (TestViabilite.objects.all(), "date")):
        annees |= {d.year for d in qs.dates(champ, "year")}
    annees.add(timezone.localdate().year)
    return sorted(annees, reverse=True)


def en_lignes_csv(stats):
    """Mise à plat pour l'export : une ligne par indicateur."""
    s, lignes = stats, [("Section", "Indicateur", "Valeur")]
    c, d, v = s["conservation"], s["distribution"], s["ventes"]

    for libelle, cle in [("Accessions actives", "accessions_actives"),
                         ("Accessions nouvelles dans l'année", "accessions_nouvelles"),
                         ("Accessions publiées au catalogue", "accessions_publiees"),
                         ("Accessions passées en historique", "accessions_historiques"),
                         ("Lots", "lots"), ("Lots sous le seuil", "lots_bloques"),
                         ("Tests de viabilité réalisés", "tests_realises"),
                         ("Taux de germination moyen (%)", "taux_moyen"),
                         ("Régénérations terminées", "regenerations_terminees")]:
        lignes.append(("Conservation", libelle, c[cle]))
    for d_ in c["par_domaine"]:
        lignes.append(("Conservation", f"Accessions · {d_['libelle']}", d_["accessions"]))

    for libelle, cle in [("Demandes déposées", "demandes_deposees"),
                         ("Demandes acceptées", "demandes_acceptees"),
                         ("Demandes refusées", "demandes_refusees"),
                         ("Accessions distribuées", "accessions_servies")]:
        lignes.append(("Distribution", libelle, d[cle]))
    for a in d["par_accord"]:
        lignes.append(("Distribution", f"Demandes · {a['libelle']}", a["demandes"]))

    for libelle, cle in [("Commandes", "commandes"),
                         ("Commandes livrées ou retirées", "commandes_livrees"),
                         ("Chiffre d'affaires (Ar)", "chiffre_affaires"),
                         ("Encaissé (Ar)", "encaisse"),
                         ("Reste à encaisser (Ar)", "reste_a_encaisser"),
                         ("Clients distincts", "clients")]:
        lignes.append(("Ventes", libelle, v[cle]))
    for m in v["par_mois"]:
        lignes.append(("Ventes", f"Commandes · {m['mois']}", m["commandes"]))
    return lignes
