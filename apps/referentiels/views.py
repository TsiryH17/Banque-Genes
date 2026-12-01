from rest_framework import viewsets

from apps.core.models import Role
from apps.core.permissions import (DroitsParRole,
                                    LectureSeulePourLesAutres)
from apps.referentiels.models import Descripteur, Emplacement, Partenaire, Site, Taxon
from apps.referentiels.serializers import (DescripteurSerializer, EmplacementSerializer,
                                           PartenaireSerializer, SiteSerializer,
                                           TaxonSerializer)


class ReferentielViewSet(viewsets.ModelViewSet):
    """Les référentiels se consultent par tous et s'administrent par la direction."""
    permission_classes = [LectureSeulePourLesAutres]


class TaxonViewSet(ReferentielViewSet):
    """Le curateur peut déclarer un taxon absent du référentiel : c'est le cas
    dès qu'une collecte rapporte une espèce nouvelle pour la banque."""
    permission_classes = [DroitsParRole]
    roles_lecture = [r.value for r in Role]
    roles_ecriture = [Role.CURATEUR, Role.DIRECTION]
    queryset = Taxon.objects.all()
    serializer_class = TaxonSerializer
    filterset_fields = ["domaine", "culture", "genre"]
    search_fields = ["genre", "espece", "nom_commun", "nom_malgache", "culture"]


class SiteViewSet(ReferentielViewSet):
    queryset = Site.objects.all()
    serializer_class = SiteSerializer
    filterset_fields = ["region", "actif", "point_de_retrait"]
    search_fields = ["code", "nom", "region", "commune"]


class EmplacementViewSet(ReferentielViewSet):
    queryset = Emplacement.objects.select_related("site", "parent")
    serializer_class = EmplacementSerializer
    filterset_fields = ["site", "type_conservation", "parent"]
    search_fields = ["code", "libelle"]


class PartenaireViewSet(ReferentielViewSet):
    permission_classes = [DroitsParRole]
    roles_lecture = [r.value for r in Role]
    roles_ecriture = [Role.CURATEUR, Role.COMMERCIAL, Role.DIRECTION]
    queryset = Partenaire.objects.all()
    serializer_class = PartenaireSerializer
    filterset_fields = ["type", "pays"]
    search_fields = ["nom", "contact", "code_wiews"]


class DescripteurViewSet(ReferentielViewSet):
    queryset = Descripteur.objects.all()
    serializer_class = DescripteurSerializer
    filterset_fields = ["domaine", "culture", "type_valeur"]
    search_fields = ["code", "libelle"]
