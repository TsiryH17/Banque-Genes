from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.comptes import mot_de_passe_provisoire
from apps.core.notifications_acces import (acces_ouvert, acces_refuse,
                                            prevenir_administrateurs)
from apps.core.models import JournalAudit, Role, Utilisateur
from apps.core.permissions import DroitsParRole
from apps.core.serializers import (ChangementMotDePasseSerializer,
                                   DemandeAccesSerializer, JournalAuditSerializer,
                                   RefusAccesSerializer, UtilisateurSerializer,
                                   ValidationAccesSerializer)


class UtilisateurViewSet(viewsets.ModelViewSet):
    queryset = Utilisateur.objects.all().prefetch_related("sites")
    serializer_class = UtilisateurSerializer
    permission_classes = [DroitsParRole]
    roles_lecture = [Role.ADMIN, Role.DIRECTION]
    roles_ecriture = [Role.ADMIN]
    filterset_fields = ["role", "is_active"]
    search_fields = ["username", "first_name", "last_name", "email"]

    def get_queryset(self):
        """Deux listes distinctes : les comptes, et les demandes en attente.

        Le tri ne vaut que pour la liste : appliqué partout, il rendrait
        introuvable une demande qu'on va justement valider.
        """
        qs = super().get_queryset()
        if self.action != "list":
            return qs
        if self.request.query_params.get("en_attente") == "1":
            return qs.filter(demande_en_attente=True).order_by("date_demande")
        return qs.filter(demande_en_attente=False)

    @action(detail=False, methods=["get"], permission_classes=[IsAuthenticated])
    def moi(self, request):
        """Profil de l'utilisateur connecté : sert à afficher le menu du back office."""
        return Response(UtilisateurSerializer(request.user).data)

    # -- Ouverture d'un compte ------------------------------------------------
    def perform_create(self, serializer):
        """Crée le compte avec un mot de passe provisoire, à changer aussitôt.

        L'administrateur ne choisit pas le mot de passe de ses collègues : il
        leur transmet celui-ci, qui ne sert qu'une fois.
        """
        provisoire = mot_de_passe_provisoire()
        utilisateur = serializer.save(doit_changer_mot_de_passe=True)
        utilisateur.set_password(provisoire)
        utilisateur.save(update_fields=["password", "doit_changer_mot_de_passe"])
        # Transmis à la réponse, et nulle part ailleurs : jamais en base en
        # clair, jamais dans le journal.
        self._provisoire = provisoire
        JournalAudit.tracer(self.request.user, JournalAudit.Action.CREATION, utilisateur)

    def create(self, request, *args, **kwargs):
        reponse = super().create(request, *args, **kwargs)
        reponse.data["mot_de_passe_provisoire"] = self._provisoire
        return reponse

    def perform_update(self, serializer):
        cible = self.get_object()
        demandeur = self.request.user
        nouveau_role = serializer.validated_data.get("role", cible.role)
        actif = serializer.validated_data.get("is_active", cible.is_active)

        if cible.pk == demandeur.pk and (nouveau_role != Role.ADMIN or not actif):
            raise ValidationError(
                "Vous ne pouvez pas retirer votre propre accès : demandez à un "
                "autre administrateur de le faire.")

        if cible.role == Role.ADMIN and (nouveau_role != Role.ADMIN or not actif):
            autres = (Utilisateur.objects
                      .filter(role=Role.ADMIN, is_active=True)
                      .exclude(pk=cible.pk).count())
            if not autres:
                raise ValidationError(
                    "C'est le dernier administrateur actif. Nommez-en un autre "
                    "avant de modifier celui-ci, sinon plus personne ne pourra "
                    "ouvrir de compte.")

        utilisateur = serializer.save()
        JournalAudit.tracer(self.request.user, JournalAudit.Action.MODIFICATION, utilisateur)

    def destroy(self, request, *args, **kwargs):
        """Un compte ne se supprime pas : il se désactive.

        Supprimer le compte effacerait le nom derrière chaque geste déjà
        enregistré, et le journal ne répondrait plus à « qui a fait cela ».
        """
        return Response(
            {"detail": "Un compte ne se supprime pas : décochez « actif » pour "
                       "en fermer l'accès. Son nom doit rester lisible dans le "
                       "journal et sur les gestes déjà enregistrés."},
            status=status.HTTP_400_BAD_REQUEST)

    @action(detail=True, methods=["post"], url_path="reinitialiser-mot-de-passe")
    def reinitialiser_mot_de_passe(self, request, pk=None):
        """Donne un nouveau mot de passe provisoire. Pour un oubli."""
        utilisateur = self.get_object()
        provisoire = mot_de_passe_provisoire()
        utilisateur.set_password(provisoire)
        utilisateur.doit_changer_mot_de_passe = True
        utilisateur.save(update_fields=["password", "doit_changer_mot_de_passe"])
        JournalAudit.tracer(request.user, JournalAudit.Action.MODIFICATION, utilisateur,
                            libelle="Mot de passe réinitialisé")
        return Response({"mot_de_passe_provisoire": provisoire})

    # -- Demandes d'accès -----------------------------------------------------
    @action(detail=True, methods=["post"], url_path="valider-acces")
    def valider_acces(self, request, pk=None):
        """Ouvre l'accès d'une demande, avec le rôle et le périmètre décidés ici.

        Le rôle n'est jamais repris de la demande : c'est le seul endroit où
        l'on pourrait laisser quelqu'un choisir ses propres droits.
        """
        demandeur = self.get_object()
        if not demandeur.demande_en_attente:
            raise ValidationError("Cette demande a déjà été traitée.")

        serializer = ValidationAccesSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        decision = serializer.validated_data

        demandeur.role = decision["role"]
        demandeur.domaines = decision["domaines"]
        demandeur.is_active = True
        demandeur.demande_en_attente = False
        demandeur.save(update_fields=["role", "domaines", "is_active",
                                      "demande_en_attente"])
        demandeur.sites.set(decision["sites"])

        JournalAudit.tracer(request.user, JournalAudit.Action.VALIDATION, demandeur,
                            libelle=f"Accès ouvert · {demandeur} · "
                                    f"{demandeur.get_role_display()}")
        acces_ouvert(demandeur)
        return Response(UtilisateurSerializer(demandeur).data)

    @action(detail=True, methods=["post"], url_path="refuser-acces")
    def refuser_acces(self, request, pk=None):
        """Refuse une demande. Le compte n'ayant jamais servi, il est effacé.

        C'est la seule suppression possible d'un compte : il n'a aucun geste
        à son nom dans le journal, donc rien à rendre illisible. Le refus,
        lui, y est inscrit.
        """
        demandeur = self.get_object()
        if not demandeur.demande_en_attente:
            raise ValidationError("Cette demande a déjà été traitée.")

        serializer = RefusAccesSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        motif = serializer.validated_data["motif"]

        JournalAudit.tracer(request.user, JournalAudit.Action.VALIDATION, demandeur,
                            libelle=f"Demande d'accès refusée · {demandeur}",
                            motif=motif, courriel=demandeur.email)
        acces_refuse(demandeur, motif)
        demandeur.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)

    # -- Chacun son mot de passe ---------------------------------------------
    @action(detail=False, methods=["post"], url_path="changer-mot-de-passe",
            permission_classes=[IsAuthenticated])
    def changer_mot_de_passe(self, request):
        serializer = ChangementMotDePasseSerializer(
            data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        utilisateur = request.user
        utilisateur.set_password(serializer.validated_data["nouveau"])
        utilisateur.doit_changer_mot_de_passe = False
        utilisateur.save(update_fields=["password", "doit_changer_mot_de_passe"])
        return Response({"detail": "Mot de passe modifié. Reconnectez-vous."})


class JournalAuditViewSet(viewsets.ReadOnlyModelViewSet):
    """Le journal se consulte, il ne se modifie jamais."""
    queryset = JournalAudit.objects.select_related("utilisateur")
    serializer_class = JournalAuditSerializer
    permission_classes = [DroitsParRole]
    roles_lecture = [Role.ADMIN, Role.DIRECTION, Role.CURATEUR]
    filterset_fields = ["action", "modele", "utilisateur"]
    search_fields = ["libelle", "objet_id"]


class DemandeAccesView(APIView):
    """Dépôt d'une demande d'accès. Ouvert à tous, et c'est la seule.

    Ce que cette vue ne fait jamais : donner un accès. Elle enregistre un
    compte fermé, sans rôle décidé, qui n'ouvrira rien tant qu'un
    administrateur ne l'aura pas validé.
    """
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_scope = "demande_acces"

    def post(self, request):
        serializer = DemandeAccesSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        demandeur = serializer.save()
        prevenir_administrateurs(demandeur)
        return Response(
            {"detail": "Votre demande est enregistrée. Un administrateur la "
                       "validera ; vous recevrez un message dès que votre accès "
                       "sera ouvert. Vous vous connecterez alors avec "
                       "l'identifiant et le mot de passe que vous venez de choisir."},
            status=status.HTTP_201_CREATED)
