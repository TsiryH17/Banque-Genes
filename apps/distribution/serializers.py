from rest_framework import serializers

from apps.distribution.models import Demande, LigneDemande


class LigneDemandeSerializer(serializers.ModelSerializer):
    accession_numero = serializers.CharField(source="accession.numero", read_only=True)
    accession_nom = serializers.CharField(source="accession.nom_accession", read_only=True)
    lot_code = serializers.CharField(source="lot.code", read_only=True)
    unite_libelle = serializers.CharField(source="get_unite_display", read_only=True)

    class Meta:
        model = LigneDemande
        fields = ["id", "accession", "accession_numero", "accession_nom", "lot", "lot_code",
                  "quantite_demandee", "quantite_servie", "unite", "unite_libelle"]

    def validate(self, donnees):
        ligne = LigneDemande(**donnees)
        ligne.clean()
        return donnees


class DemandeSerializer(serializers.ModelSerializer):
    lignes = LigneDemandeSerializer(many=True)
    statut_libelle = serializers.CharField(source="get_statut_display", read_only=True)
    accord_libelle = serializers.CharField(source="get_type_accord_display", read_only=True)
    accord_propose = serializers.SerializerMethodField()
    decideur_nom = serializers.SerializerMethodField()

    class Meta:
        model = Demande
        fields = ["id", "reference", "demandeur", "nom_demandeur", "institution", "pays",
                  "courriel", "objet", "usage_commercial", "statut", "statut_libelle",
                  "type_accord", "accord_libelle", "accord_propose", "numero_accord",
                  "date_depot", "date_decision", "decideur", "decideur_nom",
                  "motif_decision", "date_expedition", "bordereau", "lignes"]
        read_only_fields = ["reference", "statut", "numero_accord", "date_decision",
                            "decideur", "date_expedition"]

    def get_decideur_nom(self, obj):
        return str(obj.decideur) if obj.decideur_id else ""

    def get_accord_propose(self, obj):
        """Régime déduit du matériel demandé et de l'usage déclaré."""
        return obj.accord_requis() if obj.pk else ""

    def validate_lignes(self, lignes):
        if not lignes:
            raise serializers.ValidationError("Indiquez au moins une accession demandée.")
        return lignes

    def create(self, donnees):
        lignes = donnees.pop("lignes")
        demande = Demande.objects.create(**donnees)
        for ligne in lignes:
            LigneDemande.objects.create(demande=demande, **ligne)
        return demande

    def update(self, instance, donnees):
        lignes = donnees.pop("lignes", None)
        for champ, valeur in donnees.items():
            setattr(instance, champ, valeur)
        instance.save()
        if lignes is not None:
            instance.lignes.all().delete()
            for ligne in lignes:
                LigneDemande.objects.create(demande=instance, **ligne)
        return instance


class DemandeListeSerializer(serializers.ModelSerializer):
    statut_libelle = serializers.CharField(source="get_statut_display", read_only=True)
    nombre_accessions = serializers.SerializerMethodField()

    class Meta:
        model = Demande
        fields = ["id", "reference", "nom_demandeur", "institution", "pays", "statut",
                  "statut_libelle", "type_accord", "usage_commercial", "date_depot",
                  "nombre_accessions"]

    def get_nombre_accessions(self, obj):
        return obj.lignes.count()
