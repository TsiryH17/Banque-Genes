from django.contrib import admin

from apps.conservation.models import (Accession, Lot, Mouvement, Observation, Regeneration,
                                      TestViabilite)


class LotEnLigne(admin.TabularInline):
    model = Lot
    extra = 0
    fields = ["code", "usage", "emplacement", "quantite", "unite", "dernier_taux"]
    readonly_fields = ["dernier_taux"]


@admin.register(Accession)
class AccessionAdmin(admin.ModelAdmin):
    list_display = ["numero", "nom_accession", "taxon", "domaine", "site_detenteur",
                    "statut", "visible_catalogue", "disponible_distribution"]
    list_filter = ["domaine", "statut", "visible_catalogue", "disponible_distribution",
                   "type_conservation", "site_detenteur"]
    search_fields = ["numero", "nom_accession", "taxon__genre", "taxon__nom_commun"]
    autocomplete_fields = ["taxon", "collecteur", "donneur"]
    inlines = [LotEnLigne]
    fieldsets = (
        ("Identification", {"fields": ("numero", "domaine", "taxon", "nom_accession",
                                       "statut_biologique", "site_detenteur", "curateur")}),
        ("Origine et collecte (confidentiel)", {
            "fields": ("pays_origine", "lieu_collecte", "latitude", "longitude", "altitude",
                       "date_acquisition", "collecteur", "donneur", "numero_donneur")}),
        ("Conservation", {"fields": ("type_conservation", "duplication_site")}),
        ("Diffusion", {"fields": ("statut", "visible_catalogue", "disponible_distribution",
                                  "sous_smta", "remarques")}),
    )

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Lot)
class LotAdmin(admin.ModelAdmin):
    list_display = ["__str__", "usage", "emplacement", "quantite", "unite",
                    "dernier_taux", "bloque"]
    list_filter = ["usage", "unite", "emplacement__site", "accession__domaine"]
    search_fields = ["code", "accession__numero"]
    readonly_fields = ["dernier_taux", "date_dernier_test"]

    @admin.display(boolean=True, description="bloqué")
    def bloque(self, obj):
        return obj.bloque


@admin.register(TestViabilite)
class TestViabiliteAdmin(admin.ModelAdmin):
    list_display = ["lot", "date", "taux_germination", "operateur"]
    list_filter = ["date"]
    search_fields = ["lot__code", "lot__accession__numero"]


@admin.register(Mouvement)
class MouvementAdmin(admin.ModelAdmin):
    list_display = ["date", "lot", "type", "quantite", "motif", "utilisateur"]
    list_filter = ["type", "date"]
    search_fields = ["lot__code", "motif", "reference"]

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(Regeneration)
class RegenerationAdmin(admin.ModelAdmin):
    list_display = ["lot_source", "campagne", "statut", "date_semis", "date_recolte"]
    list_filter = ["statut", "campagne"]


@admin.register(Observation)
class ObservationAdmin(admin.ModelAdmin):
    list_display = ["accession", "descripteur", "valeur", "campagne"]
    list_filter = ["descripteur", "campagne"]
    search_fields = ["accession__numero"]
