from rest_framework import serializers

from apps.referentiels.models import Descripteur, Emplacement, Partenaire, Site, Taxon


class TaxonSerializer(serializers.ModelSerializer):
    nom_scientifique = serializers.CharField(source="__str__", read_only=True)

    class Meta:
        model = Taxon
        fields = ["id", "domaine", "genre", "espece", "sous_taxon", "nom_scientifique",
                  "nom_commun", "nom_malgache", "culture", "seuil_germination"]
        # L'unicité porte sur (genre, espèce, sous-taxon). Sans ces valeurs par
        # défaut, l'API réclamerait un sous-taxon que la plupart des taxons
        # n'ont pas : un message incompréhensible pour le curateur qui saisit.
        extra_kwargs = {
            "espece": {"required": False, "default": ""},
            "sous_taxon": {"required": False, "default": ""},
        }


class SiteSerializer(serializers.ModelSerializer):
    class Meta:
        model = Site
        fields = ["id", "code", "nom", "region", "commune", "latitude", "longitude",
                  "point_de_retrait", "actif"]


class EmplacementSerializer(serializers.ModelSerializer):
    chemin = serializers.CharField(read_only=True)
    site_nom = serializers.CharField(source="site.nom", read_only=True)

    class Meta:
        model = Emplacement
        fields = ["id", "site", "site_nom", "parent", "code", "libelle", "chemin",
                  "type_conservation"]


class PartenaireSerializer(serializers.ModelSerializer):
    class Meta:
        model = Partenaire
        fields = ["id", "nom", "type", "pays", "code_wiews", "contact"]


class DescripteurSerializer(serializers.ModelSerializer):
    class Meta:
        model = Descripteur
        fields = ["id", "code", "libelle", "domaine", "culture", "type_valeur",
                  "unite", "options", "ordre"]
