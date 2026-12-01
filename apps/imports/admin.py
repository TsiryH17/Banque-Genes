from django.contrib import admin

from apps.imports.models import ImportFichier, LigneRejetee


class LigneRejeteeEnLigne(admin.TabularInline):
    model = LigneRejetee
    extra = 0
    readonly_fields = ["numero_ligne", "donnees", "erreurs"]

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(ImportFichier)
class ImportFichierAdmin(admin.ModelAdmin):
    list_display = ["nom_original", "type_import", "departement", "date", "statut",
                    "lignes_total", "lignes_acceptees", "lignes_rejetees"]
    list_filter = ["type_import", "statut"]
    search_fields = ["nom_original", "departement"]
    readonly_fields = ["lignes_total", "lignes_acceptees", "lignes_rejetees", "rapport"]
    inlines = [LigneRejeteeEnLigne]
