from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from apps.ventes.partage import apercu_produit

admin.site.site_header = "Semences FOFIFA"
admin.site.site_title = "Semences FOFIFA"
admin.site.index_title = "Administration"

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/auth/token/", TokenObtainPairView.as_view(), name="token"),
    path("api/auth/token/refresh/", TokenRefreshView.as_view(), name="token-refresh"),
    path("api/", include("apps.core.urls")),
    path("api/", include("apps.referentiels.urls")),
    path("api/", include("apps.conservation.urls")),
    path("api/", include("apps.imports.urls")),
    path("api/", include("apps.ventes.urls")),
    path("api/", include("apps.distribution.urls")),
    path("api/", include("apps.semences.urls")),
    # Aperçu pour WhatsApp et Facebook : hors /api/, c'est une page, pas une API.
    path("partage/produit/<int:produit_id>/", apercu_produit, name="partage-produit"),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
