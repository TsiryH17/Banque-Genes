"""Droits d'accès par rôle — matrice de la section 4 du cahier des charges."""
from rest_framework.permissions import SAFE_METHODS, BasePermission

from apps.core.models import Role

LECTURE = {"list", "retrieve", "metadata"}


class DroitsParRole(BasePermission):
    """Autorise selon le rôle de l'utilisateur.

    Chaque vue déclare :
        roles_lecture  : rôles pouvant consulter
        roles_ecriture : rôles pouvant créer et modifier
        roles_validation : rôles pouvant valider (actions sensibles)
        actions_consultation : actions en POST qui n'écrivent rien
    """
    message = "Votre rôle ne permet pas cette action."

    def has_permission(self, request, view):
        utilisateur = request.user
        if not (utilisateur and utilisateur.is_authenticated):
            return False
        if utilisateur.is_superuser or utilisateur.role == Role.ADMIN:
            return True

        roles_lecture = set(getattr(view, "roles_lecture", []) or [r.value for r in Role])
        roles_ecriture = set(getattr(view, "roles_ecriture", []))
        roles_validation = set(getattr(view, "roles_validation", []))

        if request.method in SAFE_METHODS:
            return utilisateur.role in roles_lecture

        action = getattr(view, "action", None)
        if action in getattr(view, "actions_validation", ()):
            return utilisateur.role in roles_validation
        # Certaines actions sont en POST parce qu'elles prennent un corps de
        # requête, non parce qu'elles modifient quelque chose : une simulation
        # de plan, par exemple. Les soumettre aux droits d'écriture
        # interdisait de calculer à qui n'a pas le droit d'enregistrer — soit
        # exactement le commercial qui reçoit une commande et veut savoir si
        # elle est tenable.
        if action in getattr(view, "actions_consultation", ()):
            return utilisateur.role in roles_lecture
        return utilisateur.role in roles_ecriture


class LectureSeulePourLesAutres(BasePermission):
    """Tout le monde lit, seuls l'administrateur et la direction écrivent."""

    def has_permission(self, request, view):
        utilisateur = request.user
        if not (utilisateur and utilisateur.is_authenticated):
            return False
        if request.method in SAFE_METHODS:
            return True
        return utilisateur.is_superuser or utilisateur.role in (Role.ADMIN, Role.DIRECTION)
