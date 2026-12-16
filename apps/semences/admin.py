from django.contrib import admin

from apps.semences.models import (BaremeMultiplication, DemandeSemence,
                                   EtapeMultiplication, Incident, Parcelle,
                                   PlanMultiplication, ReleveTerrain)


@admin.register(BaremeMultiplication)
class BaremeAdmin(admin.ModelAdmin):
    list_display = ["__str__", "accession", "taxon", "dose_semis_kg_ha",
                    "rendement_kg_ha", "taux_perte_pourcent", "duree_cycle_jours"]
    search_fields = ["accession__numero", "taxon__nom_commun"]


@admin.register(DemandeSemence)
class DemandeAdmin(admin.ModelAdmin):
    list_display = ["numero", "demandeur", "accession", "quantite_kg", "campagne",
                    "statut", "priorite"]
    list_filter = ["statut", "priorite", "campagne"]
    search_fields = ["numero", "demandeur", "organisme"]


class EtapeEnLigne(admin.TabularInline):
    model = EtapeMultiplication
    extra = 0
    fields = ["rang", "generation_semee", "generation_produite", "quantite_semee_kg",
              "quantite_attendue_kg", "surface_ha", "parcelle", "statut",
              "quantite_recoltee_kg"]


@admin.register(PlanMultiplication)
class PlanAdmin(admin.ModelAdmin):
    list_display = ["numero", "accession", "objectif_kg", "campagne",
                    "facteur_retenu", "statut"]
    list_filter = ["statut", "campagne"]
    search_fields = ["numero", "accession__numero"]
    inlines = [EtapeEnLigne]


@admin.register(Parcelle)
class ParcelleAdmin(admin.ModelAdmin):
    list_display = ["code", "nom", "commune", "surface_ha", "multiplicateur",
                    "localisee", "statut"]
    list_filter = ["statut", "region"]
    search_fields = ["code", "nom", "commune", "multiplicateur__nom"]


@admin.register(ReleveTerrain)
class ReleveAdmin(admin.ModelAdmin):
    list_display = ["parcelle", "date", "stade", "agent", "distance_parcelle_m",
                    "hors_parcelle"]
    list_filter = ["hors_parcelle", "stade"]
    search_fields = ["parcelle__code"]
    readonly_fields = ["distance_parcelle_m", "hors_parcelle"]


@admin.register(Incident)
class IncidentAdmin(admin.ModelAdmin):
    list_display = ["type", "date", "gravite", "perte_estimee_pourcent", "parcelle",
                    "statut"]
    list_filter = ["type", "gravite", "statut"]
    search_fields = ["description", "parcelle__code"]
