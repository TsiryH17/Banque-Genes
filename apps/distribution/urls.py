from rest_framework.routers import DefaultRouter

from apps.distribution.views import DemandeViewSet

router = DefaultRouter()
router.register("demandes", DemandeViewSet)

urlpatterns = router.urls
