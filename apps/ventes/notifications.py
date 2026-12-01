"""Messages envoyés au client : courriel et SMS.

Le SMS passe par une passerelle enfichable. En développement, elle écrit dans
le journal : on voit le message sans dépendre d'un opérateur. En production,
remplacez `PASSERELLE_SMS` dans les réglages par la classe de votre
fournisseur, qui n'a qu'à exposer `envoyer(numero, texte)`.
"""
import logging

from django.conf import settings
from django.core.mail import send_mail
from django.utils.module_loading import import_string

journal = logging.getLogger("notifications")


class PasserelleJournal:
    """Passerelle de développement : le SMS est écrit, pas envoyé."""

    def envoyer(self, numero, texte):
        journal.info("SMS à %s : %s", numero, texte)
        return True


def _passerelle():
    chemin = getattr(settings, "PASSERELLE_SMS", None)
    if not chemin:
        return PasserelleJournal()
    return import_string(chemin)()


def envoyer_sms(numero, texte):
    if not numero:
        return False
    try:
        return _passerelle().envoyer(numero, texte)
    except Exception:  # une panne d'opérateur ne doit pas casser la commande
        journal.exception("Envoi du SMS à %s impossible", numero)
        return False


def envoyer_courriel(destinataire, sujet, corps):
    if not destinataire:
        return False
    try:
        send_mail(sujet, corps, settings.DEFAULT_FROM_EMAIL, [destinataire],
                  fail_silently=False)
        return True
    except Exception:
        journal.exception("Envoi du courriel à %s impossible", destinataire)
        return False


# --- Messages métier --------------------------------------------------------

def commande_enregistree(commande):
    client = commande.client
    total = f"{commande.total:,.0f}".replace(",", " ")
    envoyer_sms(client.telephone,
                f"FOFIFA : commande {commande.numero} enregistrée, {total} Ar. "
                "Nous vous recontactons pour confirmer le paiement.")
    envoyer_courriel(
        client.email,
        f"Votre commande {commande.numero} — FOFIFA",
        f"Bonjour {client.nom},\n\n"
        f"Votre commande {commande.numero} est enregistrée pour un montant de "
        f"{total} Ar.\n\n"
        f"Mode de retrait : {commande.get_mode_retrait_display()}"
        + (f" — {commande.site_retrait.nom}" if commande.site_retrait else "")
        + "\n\nLe FOFIFA vous recontacte au numéro indiqué pour confirmer le "
        "paiement. Vous pouvez suivre votre commande sur le site avec ce numéro "
        "et votre téléphone.\n\nBanque de gènes du FOFIFA")


def commande_prete(commande):
    client = commande.client
    lieu = commande.site_retrait.nom if commande.site_retrait else "l'adresse indiquée"
    envoyer_sms(client.telephone,
                f"FOFIFA : votre commande {commande.numero} est prête à {lieu}.")
    envoyer_courriel(
        client.email,
        f"Votre commande {commande.numero} est prête — FOFIFA",
        f"Bonjour {client.nom},\n\n"
        f"Votre commande {commande.numero} est prête à {lieu}.\n\n"
        "Banque de gènes du FOFIFA")


def demande_decidee(demande):
    if demande.statut == demande.Statut.ACCEPTEE:
        sujet = f"Demande {demande.reference} acceptée"
        corps = (f"Bonjour,\n\nVotre demande {demande.reference} est acceptée.\n"
                 f"Accord applicable : {demande.get_type_accord_display()} "
                 f"({demande.numero_accord}).\n\n"
                 "Le matériel sera expédié et vous recevrez le bordereau d'envoi.\n\n"
                 "Banque de gènes du FOFIFA")
    else:
        sujet = f"Demande {demande.reference} refusée"
        corps = (f"Bonjour,\n\nVotre demande {demande.reference} ne peut pas être "
                 f"satisfaite.\n\nMotif : {demande.motif_decision}\n\n"
                 "Banque de gènes du FOFIFA")
    envoyer_courriel(demande.courriel, sujet, corps)
