from rest_framework.routers import DefaultRouter

from django.urls import path

from apps.core.views import (DemandeAccesView, JournalAuditViewSet,
                             UtilisateurViewSet)

router = DefaultRouter()
router.register("utilisateurs", UtilisateurViewSet)
router.register("journal", JournalAuditViewSet)

urlpatterns = router.urls + [
    path("demande-acces/", DemandeAccesView.as_view(), name="demande-acces"),
]
