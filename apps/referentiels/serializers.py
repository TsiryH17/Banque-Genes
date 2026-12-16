from rest_framework import serializers

from apps.referentiels.models import (Descripteur, Emplacement, Partenaire, Site,
                                      Taxon, Zone)


class TaxonSerializer(serializers.ModelSerializer):
    nom_scientifique = serializers.CharField(source="__str__", read_only=True)

    class Meta:
        model = Taxon
        fields = ["id", "domaine", "filiere", "genre", "espece", "sous_taxon",
                  "nom_scientifique", "nom_commun", "nom_malgache", "culture",
                  "seuil_germination"]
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


class ZoneSerializer(serializers.ModelSerializer):
    """Zone administrative, sans son contour détaillé.

    Le contour d'origine peut peser plusieurs milliers de points ; il sert aux
    calculs côté serveur et n'a rien à faire dans une liste déroulante.
    """
    niveau_libelle = serializers.CharField(source="get_niveau_display", read_only=True)
    parent_nom = serializers.CharField(source="parent.nom", read_only=True)
    chemin = serializers.CharField(read_only=True)
    localisee = serializers.BooleanField(read_only=True)
    enfants = serializers.IntegerField(source="nombre_enfants", read_only=True)

    class Meta:
        model = Zone
        fields = ["id", "code", "nom", "niveau", "niveau_libelle", "parent",
                  "parent_nom", "chemin", "latitude", "longitude", "localisee",
                  "enfants", "source", "actif"]
