"""Mots de passe provisoires.

Un compte ne s'ouvre pas en envoyant un mot de passe choisi par
l'administrateur : il en reçoit un provisoire, montré une seule fois, que la
personne remplace à sa première connexion. L'administrateur ne connaît donc
jamais le mot de passe courant de ses collègues.
"""
import secrets

# Sans i, l, 1, o, 0 : ce mot de passe sera recopié à la main, souvent dicté
# au téléphone.
ALPHABET = "abcdefghjkmnpqrstuvwxyz23456789"


def mot_de_passe_provisoire():
    """Trois groupes de quatre, séparés par des tirets : « k7mq-3vra-9tzp ».

    Quatorze caractères, bien au-dessus du minimum exigé, et lisible à voix
    haute sans confusion possible.
    """
    groupes = ["".join(secrets.choice(ALPHABET) for _ in range(4)) for _ in range(3)]
    return "-".join(groupes)
