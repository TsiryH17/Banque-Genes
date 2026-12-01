from django.contrib import admin

from apps.referentiels.models import Descripteur, Emplacement, Partenaire, Site, Taxon


@admin.register(Taxon)
class TaxonAdmin(admin.ModelAdmin):
    list_display = ["__str__", "nom_commun", "culture", "domaine", "seuil_germination"]
    list_filter = ["domaine", "culture"]
    search_fields = ["genre", "espece", "nom_commun", "nom_malgache"]


@admin.register(Site)
class SiteAdmin(admin.ModelAdmin):
    list_display = ["code", "nom", "region", "point_de_retrait", "actif"]
    list_filter = ["region", "actif", "point_de_retrait"]
    search_fields = ["code", "nom"]


@admin.register(Emplacement)
class EmplacementAdmin(admin.ModelAdmin):
    list_display = ["__str__", "type_conservation", "site"]
    list_filter = ["site", "type_conservation"]
    search_fields = ["code", "libelle"]


@admin.register(Partenaire)
class PartenaireAdmin(admin.ModelAdmin):
    list_display = ["nom", "type", "pays", "code_wiews"]
    list_filter = ["type", "pays"]
    search_fields = ["nom"]


@admin.register(Descripteur)
class DescripteurAdmin(admin.ModelAdmin):
    list_display = ["code", "libelle", "domaine", "type_valeur", "unite"]
    list_filter = ["domaine", "type_valeur"]
    search_fields = ["code", "libelle"]
