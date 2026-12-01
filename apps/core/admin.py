from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from apps.core.models import JournalAudit, Utilisateur


@admin.register(Utilisateur)
class UtilisateurAdmin(UserAdmin):
    list_display = ["username", "get_full_name", "role", "fonction", "is_active"]
    list_filter = ["role", "is_active"]
    fieldsets = UserAdmin.fieldsets + (
        ("FOFIFA", {"fields": ("role", "fonction", "telephone", "sites", "domaines")}),
    )
    filter_horizontal = ("groups", "user_permissions", "sites")


@admin.register(JournalAudit)
class JournalAuditAdmin(admin.ModelAdmin):
    list_display = ["date", "utilisateur", "action", "modele", "libelle"]
    list_filter = ["action", "modele"]
    search_fields = ["libelle", "objet_id"]
    date_hierarchy = "date"

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
