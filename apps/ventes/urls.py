from django.urls import path
from rest_framework.routers import DefaultRouter

from apps.ventes.views import (BoutiqueViewSet, ClientViewSet, CommandeViewSet,
                               NumeroPaiementViewSet, PaiementViewSet, ProduitViewSet,
                               TableauDeBordVentesView, ZoneLivraisonViewSet)

router = DefaultRouter()
router.register("produits", ProduitViewSet)
router.register("clients", ClientViewSet)
router.register("zones-livraison", ZoneLivraisonViewSet)
router.register("commandes", CommandeViewSet)
router.register("paiements", PaiementViewSet)
router.register("numeros-paiement", NumeroPaiementViewSet)
router.register("boutique", BoutiqueViewSet, basename="boutique")

urlpatterns = router.urls + [
    path("tableau-de-bord-ventes/", TableauDeBordVentesView.as_view(), name="tb-ventes"),
]
