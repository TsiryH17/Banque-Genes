"""Calcul du plan de multiplication, à rebours de l'objectif.

Le raisonnement tient en une ligne : pour récolter Q kilos, il faut en semer
Q divisé par le taux de multiplication. Appliqué deux fois, on remonte de la
commande jusqu'à la pré-base.

    objectif 10 000 kg, taux ×14
      rang 2 : semer   714 kg de base       → récolter 10 000 kg de certifiée
      rang 1 : semer    51 kg de pré-base   → récolter    714 kg de base

Le nombre de cultures n'est pas figé à deux. Quand la pré-base disponible ne
suffit pas, on en ajoute une : c'est précisément la question qu'un
responsable se pose en recevant une grosse commande, et la réponse ne doit pas
dépendre de l'humeur du tableur.
"""
import math
from datetime import timedelta
from decimal import Decimal

from django.conf import settings

from apps.referentiels.models import Filiere
from apps.semences.models import (KG, HA, BaremeMultiplication, EtapeMultiplication,
                                  Generation, arrondi_sup)

# Rangs successifs. Au-delà de trois cultures, on repasse par la génération
# commerciale : la réglementation semencière n'autorise pas de remonter.
ECHELLE = [Generation.PRE_BASE, Generation.BASE, Generation.CERTIFIEE,
           Generation.COMMERCIALE]

CYCLES_PAR_DEFAUT = 2
CYCLES_MAX = 3


def delai_conditionnement_jours():
    """Entre la dernière récolte et la livraison : séchage, tri, test de
    germination, ensachage. Un plan qui récolte la veille de la livraison est
    un plan qui livre de la semence humide et non contrôlée."""
    return int(getattr(settings, "DELAI_CONDITIONNEMENT_JOURS", 45))


def cycles_necessaires(objectif_kg, facteur, pre_base_disponible_kg):
    """Nombre de cultures pour atteindre l'objectif avec la pré-base en stock.

    Sans stock connu, on garde la filière réglementaire à deux cultures.
    """
    if not pre_base_disponible_kg or pre_base_disponible_kg <= 0:
        return CYCLES_PAR_DEFAUT
    besoin = Decimal(objectif_kg) / Decimal(pre_base_disponible_kg)
    if besoin <= 1:
        return 1
    cycles = math.ceil(math.log(float(besoin)) / math.log(float(facteur)))
    return max(1, min(CYCLES_MAX, cycles))


def calculer(objectif_kg, bareme, cycles=None, pre_base_disponible_kg=None,
             date_livraison=None):
    """Étapes du plan, du premier semis à la récolte finale.

    Renvoie une liste de dictionnaires, sans rien écrire en base : la même
    fonction sert à l'aperçu avant validation et à la création du plan.
    """
    objectif_kg = Decimal(str(objectif_kg))
    facteur = bareme.facteur
    if facteur <= 1:
        raise ValueError(
            "Le barème donne un taux de multiplication inférieur à 1 : "
            "multiplier ferait perdre de la semence.")
    if cycles is None:
        cycles = cycles_necessaires(objectif_kg, facteur, pre_base_disponible_kg)
    cycles = max(1, min(CYCLES_MAX, int(cycles)))

    # Quantités à semer, calculées à rebours puis remises dans l'ordre.
    a_semer, quantite = [], objectif_kg
    for _ in range(cycles):
        quantite = arrondi_sup(quantite / facteur)
        a_semer.append(quantite)
    a_semer.reverse()

    # Calendrier, aussi à rebours : la dernière récolte doit laisser le temps
    # du conditionnement avant la date promise.
    recolte_finale = None
    if date_livraison:
        recolte_finale = date_livraison - timedelta(days=delai_conditionnement_jours())

    etapes = []
    for indice, semence in enumerate(a_semer):
        rang = indice + 1
        # Dernier rang : on vise l'objectif, pas le produit du facteur, pour
        # ne pas afficher 10 012 kg là où 10 000 sont commandés.
        if rang == cycles:
            attendue = objectif_kg
        else:
            attendue = arrondi_sup(semence * facteur)
        depart = min(indice, len(ECHELLE) - 2)
        etapes.append({
            "rang": rang,
            "generation_semee": ECHELLE[depart].value,
            "generation_produite": ECHELLE[depart + 1].value,
            "quantite_semee_kg": semence,
            "quantite_attendue_kg": attendue,
            "surface_ha": Decimal(semence / bareme.dose_semis_kg_ha).quantize(HA),
            "date_semis_prevue": None,
            "date_recolte_prevue": None,
        })

    if recolte_finale:
        recolte = recolte_finale
        for etape in reversed(etapes):
            etape["date_recolte_prevue"] = recolte
            etape["date_semis_prevue"] = recolte - timedelta(
                days=int(bareme.duree_cycle_jours))
            # Entre deux cultures : séchage et tri de la semence qui sera
            # resemée. Plus court qu'avant livraison, mais pas nul.
            recolte = etape["date_semis_prevue"] - timedelta(days=21)
    return etapes


def motif_de_refus(accession):
    """Pourquoi cette variété ne se planifie pas, s'il y a une raison.

    Une culture de rente n'a pas de rangs : la question « combien de pré-base
    pour dix tonnes de vanille ? » n'a pas de réponse, et un plan vide serait
    pire qu'un refus clair.
    """
    taxon = accession.taxon
    if taxon and taxon.filiere == Filiere.RENTE:
        return (f"{taxon.nom_commun} est une culture de rente : il n'y a ni "
                "pré-base ni base. La récolte entre au magasin telle quelle et "
                "se vend sur le stock disponible — voir l'écran "
                "« Cultures de rente ».")
    return None


def apercu(accession, objectif_kg, cycles=None, pre_base_disponible_kg=None,
           date_livraison=None):
    """Aperçu complet, tel qu'affiché avant d'enregistrer un plan."""
    refus = motif_de_refus(accession)
    if refus:
        return {"possible": False, "motif": refus, "etapes": []}
    bareme = BaremeMultiplication.pour(accession)
    if bareme is None:
        return {
            "possible": False,
            "motif": ("Aucun barème de multiplication pour cette variété. "
                      "Renseignez la dose de semis et le rendement en semence "
                      "avant de planifier."),
            "etapes": [],
        }
    try:
        etapes = calculer(objectif_kg, bareme, cycles=cycles,
                          pre_base_disponible_kg=pre_base_disponible_kg,
                          date_livraison=date_livraison)
    except ValueError as erreur:
        return {"possible": False, "motif": str(erreur), "etapes": []}

    besoin = etapes[0]["quantite_semee_kg"]
    disponible = (Decimal(str(pre_base_disponible_kg))
                  if pre_base_disponible_kg is not None else None)
    return {
        "possible": True,
        "motif": "",
        "bareme": {
            "id": bareme.pk,
            "portee": "accession" if bareme.accession_id else "taxon",
            "facteur": str(bareme.facteur),
            "dose_semis_kg_ha": str(bareme.dose_semis_kg_ha),
            "rendement_kg_ha": str(bareme.rendement_kg_ha),
            "taux_perte_pourcent": str(bareme.taux_perte_pourcent),
            "duree_cycle_jours": bareme.duree_cycle_jours,
        },
        "cycles": len(etapes),
        "besoin_pre_base_kg": str(besoin),
        "pre_base_disponible_kg": str(disponible) if disponible is not None else None,
        "pre_base_suffisante": None if disponible is None else disponible >= besoin,
        "surface_totale_ha": str(sum((etape["surface_ha"] for etape in etapes),
                                     Decimal("0")).quantize(HA)),
        "etapes": [{**etape,
                    "quantite_semee_kg": str(etape["quantite_semee_kg"]),
                    "quantite_attendue_kg": str(etape["quantite_attendue_kg"]),
                    "surface_ha": str(etape["surface_ha"]),
                    "date_semis_prevue": (etape["date_semis_prevue"].isoformat()
                                          if etape["date_semis_prevue"] else None),
                    "date_recolte_prevue": (etape["date_recolte_prevue"].isoformat()
                                            if etape["date_recolte_prevue"] else None)}
                   for etape in etapes],
    }


def construire(plan, cycles=None, pre_base_disponible_kg=None):
    """Crée ou refait les étapes d'un plan encore en brouillon."""
    if not plan.modifiable:
        raise ValueError(
            "Ce plan n'est plus un brouillon : ses étapes sont engagées sur le "
            "terrain. Créez un nouveau plan plutôt que de réécrire celui-ci.")
    refus = motif_de_refus(plan.accession)
    if refus:
        raise ValueError(refus)
    bareme = BaremeMultiplication.pour(plan.accession)
    if bareme is None:
        raise ValueError("Aucun barème de multiplication pour cette variété.")
    etapes = calculer(plan.objectif_kg, bareme, cycles=cycles,
                      pre_base_disponible_kg=pre_base_disponible_kg,
                      date_livraison=plan.date_livraison)
    plan.etapes.all().delete()
    EtapeMultiplication.objects.bulk_create(
        [EtapeMultiplication(plan=plan, **etape) for etape in etapes])
    plan.facteur_retenu = bareme.facteur
    plan.save(update_fields=["facteur_retenu", "modifie_le"])
    return plan.etapes.order_by("rang")


def projection(plan):
    """Où en est le plan, et combien il manquera si rien ne change.

    On suit la chaîne : la récolte d'un rang est la semence du suivant. Si le
    rang 1 ne donne que la moitié de l'attendu, le rang 2 ne pourra semer que
    la moitié, et l'objectif tombe de moitié aussi — même si sa parcelle se
    porte bien. C'est ce que le tableur de fin de campagne découvre trop tard.
    """
    etapes = list(plan.etapes.order_by("rang").prefetch_related("incidents"))
    if not etapes:
        return {"objectif_kg": str(plan.objectif_kg), "projection_kg": None,
                "deficit_kg": None, "taux_couverture": None, "etapes": [],
                "alerte": "Plan sans étapes : lancez le calcul."}

    facteur = plan.facteur_retenu or Decimal("1")
    details, disponible = [], None
    for etape in etapes:
        attendue = etape.quantite_attendue_kg
        if disponible is None:
            # Premier rang : on part de ce qui est prévu au semis.
            projetee = etape.production_projetee_kg
        else:
            # Rangs suivants : on ne peut semer que ce que le rang d'avant a
            # réellement donné, dans la limite de ce qui était prévu.
            semence = min(disponible, etape.quantite_semee_kg)
            if etape.quantite_recoltee_kg is not None:
                projetee = etape.quantite_recoltee_kg
            else:
                part = (semence / etape.quantite_semee_kg
                        if etape.quantite_semee_kg else Decimal("0"))
                projetee = (etape.production_projetee_kg * part).quantize(KG)
        details.append({
            "rang": etape.rang,
            "generation_produite": etape.generation_produite,
            "quantite_semee_kg": str(etape.quantite_semee_kg),
            "quantite_attendue_kg": str(attendue),
            "quantite_recoltee_kg": (str(etape.quantite_recoltee_kg)
                                     if etape.quantite_recoltee_kg is not None else None),
            "production_projetee_kg": str(projetee),
            "perte_signalee_pourcent": str(etape.perte_signalee_pourcent),
            "statut": etape.statut,
            "en_retard": etape.en_retard,
        })
        disponible = projetee

    projetee = disponible
    deficit = plan.objectif_kg - projetee
    taux = (projetee / plan.objectif_kg * 100).quantize(Decimal("0.1")) \
        if plan.objectif_kg else None
    return {
        "objectif_kg": str(plan.objectif_kg),
        "projection_kg": str(projetee),
        "deficit_kg": str(deficit) if deficit > 0 else "0.00",
        "taux_couverture": str(taux) if taux is not None else None,
        "facteur_retenu": str(facteur),
        "etapes": details,
        "alerte": _message_projection(deficit, taux),
    }


def _message_projection(deficit, taux):
    if taux is None or deficit <= 0:
        return ""
    from apps.semences.alertes import nombre
    # Au kilo près : sur cinq tonnes manquantes, les centigrammes sont du
    # bruit, et ils allongent une phrase qu'on lit dans une liste d'alertes.
    manque, part = nombre(deficit, 0), nombre(taux, 1)
    if taux < 50:
        return (f"Objectif menacé : {part} % seulement de la quantité commandée "
                f"est en vue. Il manque {manque} kg.")
    if taux < 90:
        return (f"Déficit prévisible de {manque} kg ({part} % de couverture). "
                "Cherchez une parcelle ou un multiplicateur de renfort.")
    return f"Léger déficit prévisible : {manque} kg."
