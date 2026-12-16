"""Alertes de la filière semencière, calculées à la demande.

Rien n'est stocké. Une alerte est une lecture de l'état présent : la
recalculer coûte quelques requêtes, tandis qu'une table d'alertes se remplit
de lignes périmées que plus personne ne croit. Les incidents, eux, sont des
faits : ceux-là sont enregistrés.

Ordre de lecture voulu : ce qui est irréversible d'abord (objectif manqué,
culture ailleurs), ce qui se rattrape ensuite (retards, relevés manquants).
"""
from datetime import timedelta
from decimal import Decimal

from django.db.models import Max, Q
from django.utils import timezone

from apps.semences.models import (EtapeMultiplication, Incident, Parcelle,
                                  PlanMultiplication, ReleveTerrain)
from apps.semences.plan import projection

# Au-delà de ce silence, une parcelle semée n'est plus suivie : personne n'y
# est passé depuis un mois et demi, et c'est le délai au bout duquel un champ
# abandonné ou déplacé passe inaperçu jusqu'à la récolte.
JOURS_SANS_RELEVE = 45

NIVEAUX = {"CRITIQUE": 0, "ALERTE": 1, "VIGILANCE": 2}


def nombre(valeur, decimales=2):
    """Écriture française : espace fine comme séparateur de milliers, virgule
    décimale, et pas de décimales inutiles. « 5 048,49 kg » plutôt que
    « 5048.49 kg », qui se lit mal et fait étranger sur un écran malgache."""
    if valeur is None:
        return "—"
    entier = f"{Decimal(valeur):,.{decimales}f}"
    entier = entier.replace(",", " ").replace(".", ",")
    if "," in entier:
        entier = entier.rstrip("0").rstrip(",")
    return entier


def _alerte(niveau, type_, message, titre=None, detail=None, sujet=None, **liens):
    """Une alerte.

    `message` reste la phrase complète, lisible seule. `titre` et `detail`
    la redisent en deux temps pour l'écran Campagne, qui regroupe les
    alertes par `sujet` — une parcelle ou un plan. Sans ce regroupement, une
    parcelle frappée d'un cyclone, d'un relevé égaré et d'un incident
    occupait trois lignes, chacune répétant son code et deux liens : le
    responsable lisait trois fois le même sujet sans voir qu'il n'y en avait
    qu'un.
    """
    return {"niveau": niveau, "type": type_, "message": message,
            "titre": titre or message, "detail": detail or "",
            **(sujet or {}), **liens}


def _sujet_parcelle(parcelle):
    return {"sujet_cle": f"parcelle-{parcelle.pk}", "sujet_type": "parcelle",
            "sujet_titre": f"{parcelle.code} — {parcelle.nom}"}


def _sujet_plan(plan):
    variete = getattr(plan.accession, "numero", "")
    return {"sujet_cle": f"plan-{plan.pk}", "sujet_type": "plan",
            "sujet_titre": f"{plan.numero}" + (f" — {variete}" if variete else "")}


def alertes_plans():
    """Déficits prévisibles, par rapport à l'objectif de chaque plan actif."""
    resultats = []
    plans = (PlanMultiplication.objects
             .filter(statut__in=[PlanMultiplication.Statut.VALIDE,
                                 PlanMultiplication.Statut.EN_COURS])
             .select_related("accession", "demande")
             .prefetch_related("etapes__incidents"))
    for plan in plans:
        etat = projection(plan)
        taux = etat.get("taux_couverture")
        if not etat.get("alerte") or taux is None:
            continue
        taux = Decimal(taux)
        niveau = "CRITIQUE" if taux < 50 else ("ALERTE" if taux < 90 else "VIGILANCE")
        resultats.append(_alerte(
            niveau, "DEFICIT_PREVISIONNEL",
            f"{plan.numero} ({plan.accession.numero}) : {etat['alerte']}",
            titre=f"Objectif menacé : {nombre(taux, 1)} % de la commande en vue",
            detail=(f"Il manque {nombre(etat.get('deficit_kg') or 0, 0)} kg"
                    if etat.get("deficit_kg") else etat["alerte"]),
            sujet=_sujet_plan(plan),
            plan=plan.pk, plan_numero=plan.numero))
    return resultats


def alertes_pre_base():
    """Plans dont le premier rang n'a pas de semence réservée.

    Sans lot source au rang 1, la multiplication démarre sur une intention.
    """
    resultats = []
    etapes = (EtapeMultiplication.objects
              .filter(rang=1, lot_source__isnull=True,
                      plan__statut__in=[PlanMultiplication.Statut.VALIDE,
                                        PlanMultiplication.Statut.EN_COURS])
              .select_related("plan__accession"))
    for etape in etapes:
        resultats.append(_alerte(
            "ALERTE", "PRE_BASE_NON_RESERVEE",
            f"{etape.plan.numero} : aucun lot de pré-base réservé pour semer "
            f"{nombre(etape.quantite_semee_kg)} kg de {etape.plan.accession.numero}.",
            titre="Aucun lot de pré-base réservé",
            detail=f"{nombre(etape.quantite_semee_kg)} kg à semer au rang 1",
            sujet=_sujet_plan(etape.plan),
            plan=etape.plan_id, etape=etape.pk))
    return resultats


def alertes_hors_parcelle():
    """Relevés tombés hors de la parcelle déclarée, dernier d'abord."""
    resultats = []
    releves = (ReleveTerrain.objects.filter(hors_parcelle=True)
               .select_related("parcelle", "agent", "etape__plan")[:50])
    for releve in releves:
        distance = releve.distance_parcelle_m
        resultats.append(_alerte(
            "CRITIQUE", "HORS_PARCELLE",
            f"{releve.parcelle.code} : relevé du {releve.date:%d/%m/%Y} à "
            f"{nombre(distance, 0)} m de la parcelle déclarée"
            + (f" (agent : {releve.agent})" if releve.agent else "") + ".",
            titre=f"Relevé GPS à {nombre(distance, 0)} m de la parcelle",
            detail=f"le {releve.date:%d/%m/%Y}"
                   + (f", par {releve.agent}" if releve.agent else ""),
            sujet=_sujet_parcelle(releve.parcelle),
            parcelle=releve.parcelle_id, releve=releve.pk,
            plan=releve.etape.plan_id if releve.etape_id else None))
    return resultats


def alertes_parcelles_sans_position():
    """Parcelles engagées dans une culture sans aucune coordonnée.

    Tant qu'elles n'ont pas de position, le contrôle « cultivé au bon endroit »
    ne peut rien dire : c'est l'angle mort à fermer en premier.
    """
    resultats = []
    parcelles = (Parcelle.objects
                 .filter(etapes__statut__in=[EtapeMultiplication.Statut.PRETE,
                                             EtapeMultiplication.Statut.SEMEE,
                                             EtapeMultiplication.Statut.EN_CULTURE])
                 .distinct())
    for parcelle in parcelles:
        if parcelle.localisee:
            continue
        resultats.append(_alerte(
            "ALERTE", "PARCELLE_SANS_POSITION",
            f"{parcelle.code} — {parcelle.nom} : parcelle cultivée sans "
            "coordonnées. Aucun contrôle de localisation n'est possible.",
            titre="Cultivée sans coordonnées",
            detail="aucun contrôle de localisation possible",
            sujet=_sujet_parcelle(parcelle),
            parcelle=parcelle.pk))
    return resultats


def alertes_zone_declaree():
    """Parcelles dont les coordonnées ne tombent pas dans la commune cochée.

    Contrôle de saisie, et non de terrain : il compare deux déclarations
    entre elles. Une parcelle rattachée à Betafo avec des coordonnées à
    Toamasina est une erreur de frappe ou un copier-coller, pas une fraude —
    mais tant qu'elle est là, toutes les alertes de localisation qui en
    dépendent sont fausses.
    """
    resultats = []
    parcelles = (Parcelle.objects.filter(zone__isnull=False)
                 .exclude(statut=Parcelle.Statut.ABANDONNEE)
                 .select_related("zone"))
    for parcelle in parcelles:
        if parcelle.coherente_avec_zone is not False:
            continue
        resultats.append(_alerte(
            "ALERTE", "HORS_ZONE_DECLAREE",
            f"{parcelle.code} — {parcelle.nom} : les coordonnées saisies ne "
            f"tombent pas dans {parcelle.zone.chemin}. Vérifiez la position ou "
            "la zone choisie.",
            titre="Coordonnées hors de la commune déclarée",
            detail=parcelle.zone.chemin,
            sujet=_sujet_parcelle(parcelle),
            parcelle=parcelle.pk))
    return resultats


def alertes_retards():
    """Semis ou récoltes dépassés sans saisie."""
    resultats = []
    etapes = (EtapeMultiplication.objects
              .filter(plan__statut__in=[PlanMultiplication.Statut.VALIDE,
                                        PlanMultiplication.Statut.EN_COURS])
              .select_related("plan__accession", "parcelle"))
    for etape in etapes:
        if not etape.en_retard:
            continue
        if etape.date_semis_reelle is None:
            quoi, quand = "semis", etape.date_semis_prevue
        else:
            quoi, quand = "récolte", etape.date_recolte_prevue
        resultats.append(_alerte(
            "ALERTE", "RETARD_CALENDRIER",
            f"{etape.plan.numero} rang {etape.rang} : {quoi} prévu le "
            f"{quand:%d/%m/%Y}, rien de saisi depuis.",
            titre=f"{quoi.capitalize()} du rang {etape.rang} en retard",
            detail=f"prévu le {quand:%d/%m/%Y}, rien de saisi depuis",
            sujet=(_sujet_parcelle(etape.parcelle) if etape.parcelle_id
                   else _sujet_plan(etape.plan)),
            plan=etape.plan_id, etape=etape.pk))
    return resultats


def alertes_sans_releve():
    """Cultures en cours sans passage récent sur le terrain."""
    resultats = []
    limite = timezone.now() - timedelta(days=JOURS_SANS_RELEVE)
    etapes = (EtapeMultiplication.objects
              .filter(statut__in=[EtapeMultiplication.Statut.SEMEE,
                                  EtapeMultiplication.Statut.EN_CULTURE])
              .select_related("plan__accession", "parcelle")
              .annotate(dernier=Max("releves__date")))
    for etape in etapes:
        if etape.dernier and etape.dernier >= limite:
            continue
        depuis = (f"depuis le {etape.dernier:%d/%m/%Y}" if etape.dernier
                  else "jamais")
        resultats.append(_alerte(
            "VIGILANCE", "SANS_RELEVE",
            f"{etape.plan.numero} rang {etape.rang}"
            + (f" ({etape.parcelle.code})" if etape.parcelle_id else "")
            + f" : aucun relevé de terrain {depuis}.",
            titre="Pas de passage sur le terrain récemment",
            detail=f"aucun relevé {depuis}",
            sujet=(_sujet_parcelle(etape.parcelle) if etape.parcelle_id
                   else _sujet_plan(etape.plan)),
            plan=etape.plan_id, etape=etape.pk,
            parcelle=etape.parcelle_id))
    return resultats


def alertes_incidents():
    """Incidents graves encore ouverts."""
    resultats = []
    incidents = (Incident.objects
                 .filter(statut__in=[Incident.Statut.SIGNALE,
                                     Incident.Statut.EN_TRAITEMENT])
                 .filter(Q(gravite=Incident.Gravite.GRAVE)
                         | Q(gravite=Incident.Gravite.CRITIQUE))
                 .select_related("parcelle", "etape__plan__accession"))
    for incident in incidents:
        ou = incident.parcelle.code if incident.parcelle_id else (
            incident.etape.plan.numero if incident.etape_id else "—")
        # Une perte à zéro ne s'annonce pas : « perte estimée 0 % » laisse
        # croire que l'incident est sans conséquence, alors qu'il n'a
        # simplement pas encore été chiffré.
        perte = (f", perte estimée {nombre(incident.perte_estimee_pourcent, 1)} %"
                 if incident.perte_estimee_pourcent else "")
        resultats.append(_alerte(
            "CRITIQUE" if incident.gravite == Incident.Gravite.CRITIQUE else "ALERTE",
            "INCIDENT_OUVERT",
            f"{ou} : {incident.get_type_display().lower()} du "
            f"{incident.date:%d/%m/%Y}{perte}, non résolu.",
            titre=incident.get_type_display() + (
                f", perte estimée {nombre(incident.perte_estimee_pourcent, 1)} %"
                if incident.perte_estimee_pourcent else ""),
            detail=f"signalé le {incident.date:%d/%m/%Y}, non résolu",
            sujet=(_sujet_parcelle(incident.parcelle) if incident.parcelle_id
                   else _sujet_plan(incident.etape.plan) if incident.etape_id
                   else None),
            incident=incident.pk,
            parcelle=incident.parcelle_id,
            plan=incident.etape.plan_id if incident.etape_id else None))
    return resultats


def toutes():
    """Toutes les alertes, les plus graves d'abord."""
    alertes = (alertes_plans() + alertes_hors_parcelle() + alertes_incidents()
               + alertes_pre_base() + alertes_parcelles_sans_position()
               + alertes_zone_declaree() + alertes_retards() + alertes_sans_releve())
    alertes.sort(key=lambda alerte: NIVEAUX.get(alerte["niveau"], 9))
    return {
        "total": len(alertes),
        "critiques": sum(1 for a in alertes if a["niveau"] == "CRITIQUE"),
        "alertes": alertes,
    }
