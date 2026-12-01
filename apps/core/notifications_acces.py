"""Messages autour des demandes d'accès.

Une demande qui dort est une personne qui ne travaille pas : l'administrateur
est prévenu au dépôt, et le demandeur à la décision. En développement, ces
messages s'affichent dans le terminal.
"""
from apps.core.models import Role, Utilisateur
from apps.ventes.notifications import envoyer_courriel


def _administrateurs():
    return Utilisateur.objects.filter(role=Role.ADMIN, is_active=True).exclude(email="")


def prevenir_administrateurs(demandeur):
    corps = (
        f"{demandeur.get_full_name()} demande un accès à la plateforme.\n\n"
        f"Identifiant souhaité : {demandeur.username}\n"
        f"Fonction : {demandeur.fonction}\n"
        f"Courriel : {demandeur.email}\n"
        f"Téléphone : {demandeur.telephone or '—'}\n"
    )
    if demandeur.message_demande:
        corps += f"\nMessage :\n{demandeur.message_demande}\n"
    corps += ("\nAucun accès n'est ouvert pour l'instant. Rendez-vous dans "
              "l'écran « Comptes » pour décider du rôle et du périmètre, ou "
              "pour refuser.\n\n— Banque de gènes du FOFIFA")

    for administrateur in _administrateurs():
        envoyer_courriel(administrateur.email,
                         f"Demande d'accès · {demandeur.get_full_name()}", corps)


def acces_ouvert(demandeur):
    envoyer_courriel(
        demandeur.email,
        "Votre accès à la banque de gènes est ouvert",
        f"Bonjour {demandeur.first_name},\n\n"
        f"Votre accès est ouvert, avec le rôle « {demandeur.get_role_display()} ».\n"
        f"Connectez-vous avec l'identifiant « {demandeur.username} » et le mot de "
        "passe que vous avez choisi en déposant votre demande.\n\n"
        "— Banque de gènes du FOFIFA")


def acces_refuse(demandeur, motif):
    envoyer_courriel(
        demandeur.email,
        "Votre demande d'accès n'a pas été retenue",
        f"Bonjour {demandeur.first_name},\n\n"
        f"Votre demande d'accès n'a pas été retenue.\n\nMotif : {motif}\n\n"
        "Si cette décision vous paraît fondée sur un malentendu, "
        "rapprochez-vous de votre responsable.\n\n"
        "— Banque de gènes du FOFIFA")
