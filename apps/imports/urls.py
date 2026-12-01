from rest_framework.routers import DefaultRouter

from apps.imports.views import ImportFichierViewSet

router = DefaultRouter()
router.register("imports", ImportFichierViewSet)

urlpatterns = router.urls
