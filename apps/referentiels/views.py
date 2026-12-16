from django.db.models import Count
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.core.models import Role
from apps.core.permissions import (DroitsParRole,
                                    LectureSeulePourLesAutres)
from apps.referentiels.models import (Descripteur, Emplacement,
                                      NiveauAdministratif, Partenaire, Site,
                                      Taxon, Zone)
from apps.referentiels.serializers import (DescripteurSerializer, EmplacementSerializer,
                                           PartenaireSerializer, SiteSerializer,
                                           TaxonSerializer, ZoneSerializer)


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
    filterset_fields = ["domaine", "filiere", "culture", "genre"]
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


class ZoneViewSet(viewsets.ReadOnlyModelViewSet):
    """Découpage administratif issu du BD100.

    En lecture seule : ces zones viennent d'un jeu de données officiel et se
    rechargent par « importer_bd100 ». Les corriger à la main dans
    l'application les ferait diverger de la source à la première mise à jour,
    et plus personne ne saurait laquelle croire.
    """
    # Le compte d'enfants est annoté plutôt que calculé par ligne : une
    # liste de soixante communes déclenchait soixante requêtes de plus.
    queryset = (Zone.objects.select_related("parent").filter(actif=True)
                .annotate(nombre_enfants=Count("enfants")))
    serializer_class = ZoneSerializer
    permission_classes = [DroitsParRole]
    filterset_fields = ["niveau", "parent", "source"]
    search_fields = ["nom", "code"]
    ordering_fields = ["nom", "niveau"]
    ordering = ["nom"]

    @action(detail=False, methods=["get"])
    def contenant(self, request):
        """La zone la plus fine qui renferme un point.

        Sert au tracé d'un terrain : la commune et le fokontany se
        proposent d'eux-mêmes au lieu de se chercher dans quatre listes.
        """
        try:
            latitude = float(request.query_params["latitude"])
            longitude = float(request.query_params["longitude"])
        except (KeyError, ValueError):
            return Response({"detail": "latitude et longitude sont attendues."}, status=400)
        zone = Zone.contenant(latitude, longitude)
        if zone is None:
            return Response({"zone": None})
        return Response({"zone": {"id": zone.pk, "nom": zone.nom, "niveau": zone.niveau,
                                  "chemin": zone.chemin}})

    @action(detail=False, methods=["get"])
    def carte(self, request):
        """Contours allégés d'un niveau, pour le fond de carte.

        Un niveau à la fois, et jamais tous : les fokontany du pays
        représentent des dizaines de milliers de contours, que personne ne
        regarde à l'échelle d'une région.
        """
        niveau = request.query_params.get("niveau", NiveauAdministratif.REGION)
        zones = self.filter_queryset(self.get_queryset()).filter(niveau=niveau)
        parent = request.query_params.get("parent")
        if parent:
            zones = zones.filter(parent_id=parent)
        traits = []
        for zone in zones:
            contour = zone.contour_simplifie or zone.contour
            if not contour:
                continue
            traits.append({
                "id": zone.pk, "code": zone.code, "nom": zone.nom,
                "niveau": zone.niveau, "parent": zone.parent_id,
                "latitude": float(zone.latitude) if zone.latitude is not None else None,
                "longitude": float(zone.longitude) if zone.longitude is not None else None,
                "anneaux": contour,
            })
        return Response({"niveau": niveau, "zones": traits,
                         "total": zones.count(),
                         "sans_contour": zones.count() - len(traits)})
