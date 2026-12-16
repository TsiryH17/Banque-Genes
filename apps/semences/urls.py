from django.urls import include, path
from rest_framework.routers import DefaultRouter

from apps.semences.views import (AlertesSemencesView, BaremeViewSet, DemandeViewSet,
                                  EtapeViewSet, IncidentViewSet, ParcelleViewSet,
                                  PlanViewSet, PublicationProduitView, ReleveViewSet,
                                  SuiviVentesView, TableauSemencesView, TracabiliteView)

routeur = DefaultRouter()
routeur.register("baremes", BaremeViewSet, basename="bareme")
routeur.register("demandes-semence", DemandeViewSet, basename="demande-semence")
routeur.register("plans", PlanViewSet, basename="plan")
routeur.register("etapes", EtapeViewSet, basename="etape")
routeur.register("parcelles", ParcelleViewSet, basename="parcelle")
routeur.register("releves", ReleveViewSet, basename="releve")
routeur.register("incidents", IncidentViewSet, basename="incident")

urlpatterns = [
    path("", include(routeur.urls)),
    path("alertes-semences/", AlertesSemencesView.as_view(), name="alertes-semences"),
    path("tableau-semences/", TableauSemencesView.as_view(), name="tableau-semences"),
    path("tracabilite/", TracabiliteView.as_view(), name="tracabilite"),
    path("suivi-ventes/", SuiviVentesView.as_view(), name="suivi-ventes"),
    path("produits/<int:pk>/publication/", PublicationProduitView.as_view(),
         name="publication-produit"),
]
