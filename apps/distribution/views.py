from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from apps.core.models import JournalAudit, Role
from apps.core.permissions import DroitsParRole
from apps.distribution.models import Demande
from apps.distribution.serializers import DemandeListeSerializer, DemandeSerializer
from apps.ventes import notifications


class DemandeViewSet(viewsets.ModelViewSet):
    """Demandes de matériel génétique.

    Seul le curateur accepte, refuse ou expédie : c'est la règle du cahier des
    charges, « aucune sortie de matériel sans validation du curateur ».
    """
    queryset = (Demande.objects.select_related("demandeur", "decideur")
                .prefetch_related("lignes__accession", "lignes__lot"))
    permission_classes = [DroitsParRole]
    roles_lecture = [r.value for r in Role]
    roles_ecriture = [Role.CURATEUR, Role.TECHNICIEN]
    actions_validation = ("accepter", "refuser", "expedier")
    roles_validation = [Role.CURATEUR]
    filterset_fields = ["statut", "type_accord", "usage_commercial", "pays"]
    search_fields = ["reference", "nom_demandeur", "institution", "objet"]
    ordering_fields = ["date_depot", "reference"]

    def get_serializer_class(self):
        return DemandeListeSerializer if self.action == "list" else DemandeSerializer

    def perform_create(self, serializer):
        demande = serializer.save(cree_par=self.request.user, modifie_par=self.request.user)
        JournalAudit.tracer(self.request.user, JournalAudit.Action.CREATION, demande)

    def _appliquer(self, requete, methode, action_journal, **arguments):
        demande = self.get_object()
        try:
            getattr(demande, methode)(**arguments)
        except DjangoValidationError as erreur:
            raise ValidationError(getattr(erreur, "messages", [str(erreur)]))
        JournalAudit.tracer(requete.user, action_journal, demande,
                            libelle=f"{methode.capitalize()} {demande.reference}")
        if methode in ("accepter", "refuser"):
            notifications.demande_decidee(demande)
        return Response(DemandeSerializer(demande).data)

    @action(detail=True, methods=["post"])
    def accepter(self, request, pk=None):
        return self._appliquer(request, "accepter", JournalAudit.Action.SORTIE,
                               utilisateur=request.user,
                               motif=request.data.get("motif", ""))

    @action(detail=True, methods=["post"])
    def refuser(self, request, pk=None):
        return self._appliquer(request, "refuser", JournalAudit.Action.VALIDATION,
                               utilisateur=request.user,
                               motif=request.data.get("motif", ""))

    @action(detail=True, methods=["post"])
    def expedier(self, request, pk=None):
        return self._appliquer(request, "expedier", JournalAudit.Action.VALIDATION,
                               bordereau=request.data.get("bordereau", ""))
