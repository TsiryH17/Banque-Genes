from rest_framework import serializers

from apps.imports.models import ImportFichier, LigneRejetee


class LigneRejeteeSerializer(serializers.ModelSerializer):
    class Meta:
        model = LigneRejetee
        fields = ["id", "numero_ligne", "donnees", "erreurs"]


class ImportFichierSerializer(serializers.ModelSerializer):
    rejets = LigneRejeteeSerializer(many=True, read_only=True)
    utilisateur_nom = serializers.SerializerMethodField()
    statut_libelle = serializers.CharField(source="get_statut_display", read_only=True)

    class Meta:
        model = ImportFichier
        fields = ["id", "fichier", "nom_original", "type_import", "departement",
                  "utilisateur", "utilisateur_nom", "date", "statut", "statut_libelle",
                  "lignes_total", "lignes_acceptees", "lignes_rejetees", "rapport", "rejets"]
        read_only_fields = ["utilisateur", "date", "statut", "lignes_total",
                            "lignes_acceptees", "lignes_rejetees", "rapport"]

    def get_utilisateur_nom(self, obj):
        return str(obj.utilisateur) if obj.utilisateur_id else ""


class ImportFichierListeSerializer(ImportFichierSerializer):
    class Meta(ImportFichierSerializer.Meta):
        fields = [c for c in ImportFichierSerializer.Meta.fields if c != "rejets"]
