"""Ce qui demande une action cette semaine, curateur par curateur.

Une collection ne se perd pas d'un coup : elle s'éteint parce que personne n'a
regardé les bons chiffres au bon moment. Ce module rassemble ces chiffres et
les envoie, plutôt que d'attendre qu'on vienne les chercher.
"""
from datetime import timedelta

from django.conf import settings
from django.db.models import Q
from django.utils import timezone

from apps.conservation.models import Lot, Regeneration
from apps.core.models import Role, Utilisateur
from apps.ventes.notifications import envoyer_courriel, envoyer_sms

# Un test prévu dans moins de deux mois est déjà un test à préparer.
PREAVIS_TEST_JOURS = 60


def _dans_le_perimetre(qs, utilisateur, champ_site, champ_domaine):
    """Restreint une liste au périmètre du curateur, comme les écrans le font."""
    if utilisateur.voit_tout:
        return qs
    if utilisateur.domaines:
        qs = qs.filter(**{f"{champ_domaine}__in": utilisateur.domaines})
    sites = list(utilisateur.sites.values_list("pk", flat=True))
    if sites:
        qs = qs.filter(**{f"{champ_site}__in": sites})
    return qs


def lots_a_tester(utilisateur, aujourdhui=None):
    """Lots dont le test de viabilité arrive à échéance, ou n'a jamais eu lieu.

    Les lots commerciaux comptent aussi : vendre un sachet dont on ignore le
    taux de germination, c'est vendre une promesse qu'on ne peut pas tenir.
    """
    aujourdhui = aujourdhui or timezone.localdate()
    limite = aujourdhui - timedelta(
        days=365 * settings.PERIODICITE_TEST_VIABILITE_ANS - PREAVIS_TEST_JOURS)
    qs = (Lot.objects
          .filter(Q(date_dernier_test__isnull=True) | Q(date_dernier_test__lte=limite))
          .select_related("accession__taxon", "emplacement"))
    qs = _dans_le_perimetre(qs, utilisateur, "emplacement__site", "accession__domaine")
    return list(qs.order_by("date_dernier_test", "code"))


def lots_bloques(utilisateur):
    """Lots sous le seuil de germination ou de quantité, sans régénération lancée.

    Le blocage est calculé en Python (`Lot.bloque`) parce que le seuil peut être
    propre à l'accession ; le filtre SQL ne fait que dégrossir.
    """
    qs = (Lot.objects
          .filter(Q(dernier_taux__isnull=False) | Q(quantite__lt=settings.SEUIL_QUANTITE_CRITIQUE))
          .select_related("accession__taxon", "emplacement"))
    qs = _dans_le_perimetre(qs, utilisateur, "emplacement__site", "accession__domaine")

    en_cours = set(Regeneration.objects
                   .filter(statut__in=[Regeneration.Statut.PLANIFIEE,
                                       Regeneration.Statut.EN_COURS])
                   .values_list("lot_source_id", flat=True))
    return [lot for lot in qs.order_by("dernier_taux", "code")
            if lot.bloque and lot.pk not in en_cours]


def regenerations_en_retard(utilisateur, aujourdhui=None):
    """Régénérations dont la date annoncée est passée sans que rien ne bouge."""
    aujourdhui = aujourdhui or timezone.localdate()
    qs = (Regeneration.objects
          .filter(statut__in=[Regeneration.Statut.PLANIFIEE, Regeneration.Statut.EN_COURS])
          .filter(Q(statut=Regeneration.Statut.PLANIFIEE, date_semis__lt=aujourdhui)
                  | Q(statut=Regeneration.Statut.EN_COURS, date_recolte__lt=aujourdhui))
          .select_related("lot_source__accession__taxon", "parcelle"))
    qs = _dans_le_perimetre(qs, utilisateur,
                            "lot_source__emplacement__site", "lot_source__accession__domaine")
    return list(qs.order_by("date_semis"))


def alertes_de(utilisateur, aujourdhui=None):
    """Les trois listes, plus leur total. Vide si rien n'appelle d'action."""
    a_tester = lots_a_tester(utilisateur, aujourdhui)
    bloques = lots_bloques(utilisateur)
    retards = regenerations_en_retard(utilisateur, aujourdhui)
    return {
        "lots_a_tester": a_tester,
        "lots_bloques": bloques,
        "regenerations_en_retard": retards,
        "total": len(a_tester) + len(bloques) + len(retards),
    }


# --- Mise en mots -----------------------------------------------------------

def _ligne_lot(lot):
    taxon = lot.accession.taxon
    nom = lot.accession.nom_accession or (taxon.nom_commun if taxon else "")
    emplacement = str(lot.emplacement) if lot.emplacement else "emplacement non précisé"
    return f"  {lot.code} · {lot.accession.numero} {nom} · {emplacement}"


def corps_du_message(utilisateur, alertes):
    nom = utilisateur.get_full_name().strip() or utilisateur.username
    lignes = [f"Bonjour {nom},", ""]

    if alertes["lots_bloques"]:
        lignes.append(f"{len(alertes['lots_bloques'])} lot(s) sous le seuil, "
                      "sans régénération lancée — ils sont bloqués à la distribution :")
        for lot in alertes["lots_bloques"][:15]:
            taux = f"{lot.dernier_taux} %" if lot.dernier_taux is not None else "non testé"
            lignes.append(f"{_ligne_lot(lot)} · germination {taux} · "
                          f"reste {lot.quantite:g} {lot.get_unite_display()}")
        if len(alertes["lots_bloques"]) > 15:
            lignes.append(f"  … et {len(alertes['lots_bloques']) - 15} autre(s).")
        lignes.append("")

    if alertes["regenerations_en_retard"]:
        lignes.append(f"{len(alertes['regenerations_en_retard'])} régénération(s) "
                      "dont la date annoncée est passée :")
        for r in alertes["regenerations_en_retard"][:15]:
            date = r.date_recolte or r.date_semis
            lignes.append(f"  {r.lot_source.code} · campagne {r.campagne} · "
                          f"{r.get_statut_display().lower()} depuis le {date:%d/%m/%Y}")
        lignes.append("")

    if alertes["lots_a_tester"]:
        lignes.append(f"{len(alertes['lots_a_tester'])} lot(s) à tester : "
                      "le test de viabilité arrive à échéance ou n'a jamais eu lieu.")
        for lot in alertes["lots_a_tester"][:15]:
            quand = (f"dernier test le {lot.date_dernier_test:%d/%m/%Y}"
                     if lot.date_dernier_test else "jamais testé")
            lignes.append(f"{_ligne_lot(lot)} · {quand}")
        if len(alertes["lots_a_tester"]) > 15:
            lignes.append(f"  … et {len(alertes['lots_a_tester']) - 15} autre(s).")
        lignes.append("")

    lignes += ["Le détail est dans l'application, écran « Pilotage ».", "",
               "— Banque de gènes du FOFIFA"]
    return "\n".join(lignes)


def destinataires():
    """Qui reçoit : les curateurs, et la direction pour la vue d'ensemble."""
    return (Utilisateur.objects
            .filter(is_active=True, role__in=[Role.CURATEUR, Role.ADMIN, Role.DIRECTION])
            .order_by("username"))


def envoyer_alertes(aujourdhui=None, sms=False, simulation=False):
    """Envoie à chacun ses alertes. Retourne ce qui a été fait, pour le journal."""
    rapport = []
    for utilisateur in destinataires():
        alertes = alertes_de(utilisateur, aujourdhui)
        if not alertes["total"]:
            rapport.append((utilisateur, 0, False))
            continue
        if simulation:
            rapport.append((utilisateur, alertes["total"], False))
            continue
        envoye = envoyer_courriel(
            utilisateur.email,
            f"Banque de gènes : {alertes['total']} point(s) à traiter",
            corps_du_message(utilisateur, alertes))
        if sms and utilisateur.telephone:
            envoyer_sms(utilisateur.telephone,
                        f"Banque de gènes FOFIFA : {alertes['total']} point(s) a traiter "
                        f"({len(alertes['lots_bloques'])} lot(s) bloque(s)).")
        rapport.append((utilisateur, alertes["total"], envoye))
    return rapport
