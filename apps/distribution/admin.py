from django.contrib import admin

from apps.distribution.models import Demande, LigneDemande


class LigneDemandeEnLigne(admin.TabularInline):
    model = LigneDemande
    extra = 0
    autocomplete_fields = ["accession"]


@admin.register(Demande)
class DemandeAdmin(admin.ModelAdmin):
    list_display = ["reference", "nom_demandeur", "institution", "pays", "statut",
                    "type_accord", "date_depot"]
    list_filter = ["statut", "type_accord", "usage_commercial", "pays"]
    search_fields = ["reference", "nom_demandeur", "institution"]
    readonly_fields = ["reference", "numero_accord", "date_decision", "decideur"]
    inlines = [LigneDemandeEnLigne]
