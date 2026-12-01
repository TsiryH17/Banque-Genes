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
