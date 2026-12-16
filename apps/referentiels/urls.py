from rest_framework.routers import DefaultRouter

from apps.referentiels.views import (DescripteurViewSet, EmplacementViewSet,
                                     PartenaireViewSet, SiteViewSet, TaxonViewSet,
                                     ZoneViewSet)

router = DefaultRouter()
router.register("taxons", TaxonViewSet)
router.register("sites", SiteViewSet)
router.register("emplacements", EmplacementViewSet)
router.register("partenaires", PartenaireViewSet)
router.register("descripteurs", DescripteurViewSet)
router.register("zones", ZoneViewSet, basename="zone")

urlpatterns = router.urls
