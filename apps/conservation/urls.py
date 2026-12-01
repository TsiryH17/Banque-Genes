from django.urls import path
from rest_framework.routers import DefaultRouter

from apps.conservation.views import (AccessionViewSet, CataloguePublicViewSet, LotViewSet,
                                     MesAlertesView, MouvementViewSet, ObservationViewSet,
                                     RechercheCodeView,
                                     RegenerationViewSet, StatistiquesView, TableauDeBordView,
                                     TestViabiliteViewSet)

router = DefaultRouter()
router.register("accessions", AccessionViewSet)
router.register("lots", LotViewSet)
router.register("tests-viabilite", TestViabiliteViewSet)
router.register("mouvements", MouvementViewSet)
router.register("regenerations", RegenerationViewSet)
router.register("observations", ObservationViewSet)
router.register("catalogue", CataloguePublicViewSet, basename="catalogue")

urlpatterns = router.urls + [
    path("tableau-de-bord/", TableauDeBordView.as_view(), name="tableau-de-bord"),
    path("mes-alertes/", MesAlertesView.as_view(), name="mes-alertes"),
    path("statistiques/", StatistiquesView.as_view(), name="statistiques"),
    path("recherche-code/", RechercheCodeView.as_view(), name="recherche-code"),
]
