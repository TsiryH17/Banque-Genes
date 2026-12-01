from django.contrib import admin

from apps.ventes.models import (Client, Commande, LigneCommande, NumeroPaiement,
                                Paiement, Produit, ZoneLivraison)


@admin.register(Produit)
class ProduitAdmin(admin.ModelAdmin):
    list_display = ["nom", "categorie", "conditionnement", "prix", "stock_disponible",
                    "publie", "precommande"]
    list_filter = ["categorie", "domaine", "publie", "precommande"]
    search_fields = ["nom", "accession__numero"]
    autocomplete_fields = ["accession"]

    @admin.display(description="stock")
    def stock_disponible(self, obj):
        valeur = obj.stock_disponible
        return "—" if valeur is None else valeur


class LigneCommandeEnLigne(admin.TabularInline):
    model = LigneCommande
    extra = 0
    autocomplete_fields = ["produit"]


class PaiementEnLigne(admin.TabularInline):
    model = Paiement
    extra = 0
    readonly_fields = ["date"]


@admin.register(Commande)
class CommandeAdmin(admin.ModelAdmin):
    list_display = ["numero", "client", "statut", "mode_retrait", "total", "date"]
    list_filter = ["statut", "mode_retrait"]
    search_fields = ["numero", "client__nom"]
    readonly_fields = ["numero"]
    inlines = [LigneCommandeEnLigne, PaiementEnLigne]

    @admin.display(description="total (Ar)")
    def total(self, obj):
        return obj.total


@admin.register(Client)
class ClientAdmin(admin.ModelAdmin):
    list_display = ["nom", "type", "telephone", "region"]
    list_filter = ["type", "region"]
    search_fields = ["nom", "telephone", "email"]


@admin.register(Paiement)
class PaiementAdmin(admin.ModelAdmin):
    list_display = ["commande", "mode", "montant", "statut", "declare_par_client",
                    "verifie_par", "date"]
    list_filter = ["mode", "statut", "declare_par_client"]
    search_fields = ["commande__numero", "reference", "numero_payeur"]
    readonly_fields = ["date_verification", "verifie_par"]


@admin.register(NumeroPaiement)
class NumeroPaiementAdmin(admin.ModelAdmin):
    """Les numéros changent : ils doivent être modifiables sans développeur."""
    list_display = ["mode", "numero", "titulaire", "actif", "ordre"]
    list_filter = ["mode", "actif"]
    search_fields = ["numero", "titulaire"]
    ordering = ["ordre", "mode"]


@admin.register(ZoneLivraison)
class ZoneLivraisonAdmin(admin.ModelAdmin):
    list_display = ["nom", "frais", "delai_jours", "active"]
    list_filter = ["active"]
    search_fields = ["nom"]
