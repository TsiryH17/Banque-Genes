from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from apps.conservation.models import (Accession, Lot, Mouvement, Observation, Regeneration,
                                      TestViabilite)


class LotSerializer(serializers.ModelSerializer):
    accession_numero = serializers.CharField(source="accession.numero", read_only=True)
    emplacement_chemin = serializers.CharField(source="emplacement.chemin", read_only=True)
    site = serializers.CharField(source="emplacement.site.nom", read_only=True)
    unite_libelle = serializers.CharField(source="get_unite_display", read_only=True)
    usage_libelle = serializers.CharField(source="get_usage_display", read_only=True)
    bloque = serializers.BooleanField(read_only=True)
    sous_seuil_viabilite = serializers.BooleanField(read_only=True)
    vendable = serializers.BooleanField(read_only=True)
    prochain_test_du = serializers.DateField(read_only=True)

    class Meta:
        model = Lot
        fields = ["id", "accession", "accession_numero", "code", "emplacement",
                  "emplacement_chemin", "site", "usage", "usage_libelle", "quantite",
                  "unite", "unite_libelle", "date_entree", "dernier_taux",
                  "date_dernier_test", "prochain_test_du", "bloque",
                  "sous_seuil_viabilite", "vendable", "remarques"]
        read_only_fields = ["dernier_taux", "date_dernier_test"]

    def update(self, instance, donnees):
        """Toute modification de quantité passe par un mouvement d'ajustement.

        C'était le trou dans la traçabilité : sortir par l'action « sortir »
        laissait une ligne au journal, mais corriger le champ « quantité » par
        l'API ou le formulaire n'en laissait aucune. Une sortie dissimulée
        ressemblait alors à une correction d'inventaire.
        """
        nouvelle = donnees.pop("quantite", None)
        if nouvelle is not None and nouvelle != instance.quantite:
            motif = (self.context.get("request").data.get("motif_ajustement")
                     if self.context.get("request") else None)
            if not (motif or "").strip():
                raise serializers.ValidationError({"motif_ajustement": (
                    "Modifier la quantité d'un lot est un ajustement "
                    "d'inventaire : indiquez le motif, il sera inscrit au "
                    "journal des mouvements. Pour servir une demande, "
                    "utilisez « sortir » plutôt que ce champ.")})
            instance = super().update(instance, donnees)
            try:
                instance.ajuster(
                    nouvelle, motif=motif,
                    utilisateur=getattr(self.context.get("request"), "user", None),
                    reference=(self.context["request"].data.get("reference_ajustement", "")
                               if self.context.get("request") else ""))
            except DjangoValidationError as erreur:
                raise serializers.ValidationError(
                    getattr(erreur, "messages", [str(erreur)]))
            return instance
        return super().update(instance, donnees)


class TestViabiliteSerializer(serializers.ModelSerializer):
    lot_code = serializers.CharField(source="lot.code", read_only=True)

    class Meta:
        model = TestViabilite
        fields = ["id", "lot", "lot_code", "date", "taux_germination",
                  "nb_graines_testees", "humidite", "methode", "operateur"]


class MouvementSerializer(serializers.ModelSerializer):
    lot_code = serializers.CharField(source="lot.code", read_only=True)
    accession_numero = serializers.CharField(source="lot.accession.numero", read_only=True)
    accession_nom = serializers.CharField(source="lot.accession.nom_accession",
                                          read_only=True)
    unite = serializers.CharField(source="lot.get_unite_display", read_only=True)
    emplacement = serializers.CharField(source="lot.emplacement.chemin", read_only=True)
    site = serializers.CharField(source="lot.emplacement.site.nom", read_only=True)
    type_libelle = serializers.CharField(source="get_type_display", read_only=True)
    agent_nom = serializers.SerializerMethodField()
    beneficiaire_nom = serializers.CharField(source="beneficiaire.nom", read_only=True)
    plan_numero = serializers.CharField(source="etape.plan.numero", read_only=True)
    justifie = serializers.BooleanField(read_only=True)

    class Meta:
        model = Mouvement
        fields = ["id", "lot", "lot_code", "accession_numero", "accession_nom",
                  "unite", "emplacement", "site", "type", "type_libelle",
                  "quantite", "solde_apres", "motif", "reference", "date",
                  "utilisateur", "agent_nom", "beneficiaire", "beneficiaire_nom",
                  "destination", "etape", "plan_numero", "justifie"]
        read_only_fields = ["date", "solde_apres"]

    def get_agent_nom(self, mouvement):
        """Jamais vide : une sortie dont l'auteur a été supprimé du personnel
        reste une sortie, et doit se lire comme telle."""
        if not mouvement.utilisateur_id:
            return "— non identifié —"
        return str(mouvement.utilisateur)


class RegenerationSerializer(serializers.ModelSerializer):
    lot_source_code = serializers.CharField(source="lot_source.code", read_only=True)
    accession_numero = serializers.CharField(source="lot_source.accession.numero",
                                             read_only=True)

    class Meta:
        model = Regeneration
        fields = ["id", "lot_source", "lot_source_code", "accession_numero", "campagne",
                  "parcelle", "date_semis", "date_recolte", "quantite_recoltee",
                  "lot_produit", "statut", "responsable", "remarques"]


class ObservationSerializer(serializers.ModelSerializer):
    descripteur_libelle = serializers.CharField(source="descripteur.libelle", read_only=True)
    unite = serializers.CharField(source="descripteur.unite", read_only=True)

    class Meta:
        model = Observation
        fields = ["id", "accession", "descripteur", "descripteur_libelle", "unite",
                  "valeur", "date", "campagne", "operateur"]


class AccessionSerializer(serializers.ModelSerializer):
    """Vue interne : contient les données confidentielles de collecte."""
    taxon_nom = serializers.CharField(source="taxon.__str__", read_only=True)
    culture = serializers.CharField(source="taxon.nom_commun", read_only=True)
    site_nom = serializers.CharField(source="site_detenteur.nom", read_only=True)
    domaine_libelle = serializers.CharField(source="get_domaine_display", read_only=True)
    statut_biologique_libelle = serializers.CharField(
        source="get_statut_biologique_display", read_only=True)
    type_conservation_libelle = serializers.CharField(
        source="get_type_conservation_display", read_only=True)
    seuil_germination = serializers.IntegerField(read_only=True)
    alerte_viabilite = serializers.SerializerMethodField()
    nombre_lots = serializers.SerializerMethodField()

    class Meta:
        model = Accession
        fields = ["id", "numero", "domaine", "domaine_libelle", "taxon", "taxon_nom",
                  "culture", "nom_accession", "statut_biologique",
                  "statut_biologique_libelle", "site_detenteur", "site_nom", "curateur",
                  "pays_origine", "lieu_collecte", "latitude", "longitude", "altitude",
                  "date_acquisition", "collecteur", "donneur", "numero_donneur",
                  "type_conservation", "type_conservation_libelle", "duplication_site",
                  "photo", "statut", "visible_catalogue", "disponible_distribution",
                  "sous_smta",
                  "cycle_jours", "rendement", "zones_adaptees", "atouts",
                  "tolerances", "conseils_culture",
                  "seuil_germination", "alerte_viabilite", "nombre_lots", "remarques"]

    def get_alerte_viabilite(self, obj):
        return obj.a_alerte_viabilite()

    def get_nombre_lots(self, obj):
        return obj.lots.count()


class AccessionDetailSerializer(AccessionSerializer):
    lots = LotSerializer(many=True, read_only=True)
    observations = ObservationSerializer(many=True, read_only=True)

    class Meta(AccessionSerializer.Meta):
        fields = AccessionSerializer.Meta.fields + ["lots", "observations"]


class AccessionPubliqueSerializer(serializers.ModelSerializer):
    """Vue publique du catalogue : aucune donnée de collecte n'est exposée."""
    taxon_nom = serializers.CharField(source="taxon.__str__", read_only=True)
    culture = serializers.CharField(source="taxon.nom_commun", read_only=True)
    nom_malgache = serializers.CharField(source="taxon.nom_malgache", read_only=True)
    domaine_libelle = serializers.CharField(source="get_domaine_display", read_only=True)
    fiche_renseignee = serializers.BooleanField(read_only=True)
    statut_biologique_libelle = serializers.CharField(
        source="get_statut_biologique_display", read_only=True)
    # Ce qui est en vente pour cette accession : le chercheur qui lit la fiche
    # doit pouvoir passer commande sans repartir chercher dans la boutique.
    produits = serializers.SerializerMethodField()

    class Meta:
        model = Accession
        fields = ["numero", "domaine", "domaine_libelle", "taxon_nom", "culture",
                  "nom_malgache", "nom_accession", "statut_biologique",
                  "statut_biologique_libelle", "pays_origine",
                  "photo", "disponible_distribution", "sous_smta",
                  "cycle_jours", "dose_par_hectare", "altitude_min_m", "altitude_max_m",
                  "rendement", "zones_adaptees", "atouts",
                  "tolerances", "conseils_culture", "fiche_renseignee", "produits"]

    def get_produits(self, accession):
        """Les articles publiés issus de cette accession.

        Ni le lot, ni les quantités : la règle de la boutique vaut ici aussi.
        """
        return [
            {"id": produit.pk, "nom": produit.nom,
             "conditionnement": produit.conditionnement,
             "prix": str(produit.prix),
             "prix_kilo": (str(produit.prix_kilo)
                           if produit.prix_kilo is not None else None),
             "vente_au_poids": produit.vente_au_poids,
             "en_stock": produit.en_stock,
             "precommande": produit.precommande}
            for produit in accession.produits.all() if produit.publie
        ]
