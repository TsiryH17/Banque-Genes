"""Sérialiseurs du module semences."""
from decimal import Decimal

from rest_framework import serializers

from apps.semences.models import (BaremeMultiplication, DemandeSemence,
                                   EtapeMultiplication, Incident, Parcelle,
                                   PlanMultiplication, ReleveTerrain)
from apps.semences import geo


class BaremeSerializer(serializers.ModelSerializer):
    facteur = serializers.DecimalField(max_digits=8, decimal_places=2, read_only=True)
    accession_numero = serializers.CharField(source="accession.numero", read_only=True)
    taxon_nom = serializers.CharField(source="taxon.__str__", read_only=True)
    portee = serializers.SerializerMethodField()

    class Meta:
        model = BaremeMultiplication
        fields = ["id", "accession", "accession_numero", "taxon", "taxon_nom", "portee",
                  "dose_semis_kg_ha", "rendement_kg_ha", "taux_perte_pourcent",
                  "duree_cycle_jours", "facteur", "remarques"]

    def get_portee(self, bareme):
        return "accession" if bareme.accession_id else "taxon"

    def validate(self, donnees):
        accession = donnees.get("accession", getattr(self.instance, "accession", None))
        taxon = donnees.get("taxon", getattr(self.instance, "taxon", None))
        if not accession and not taxon:
            raise serializers.ValidationError(
                "Renseignez l'accession ou le taxon auquel s'applique ce barème.")
        dose = donnees.get("dose_semis_kg_ha",
                           getattr(self.instance, "dose_semis_kg_ha", None))
        rendement = donnees.get("rendement_kg_ha",
                                getattr(self.instance, "rendement_kg_ha", None))
        if dose and rendement and rendement <= dose:
            raise serializers.ValidationError({"rendement_kg_ha": (
                "Le rendement doit dépasser la dose de semis.")})
        return donnees


class EtapeSerializer(serializers.ModelSerializer):
    generation_semee_libelle = serializers.CharField(
        source="get_generation_semee_display", read_only=True)
    generation_produite_libelle = serializers.CharField(
        source="get_generation_produite_display", read_only=True)
    statut_libelle = serializers.CharField(source="get_statut_display", read_only=True)
    parcelle_code = serializers.CharField(source="parcelle.code", read_only=True)
    multiplicateur_nom = serializers.CharField(source="multiplicateur.nom", read_only=True)
    plan_numero = serializers.CharField(source="plan.numero", read_only=True)
    plan_accession = serializers.IntegerField(source="plan.accession_id", read_only=True)
    lot_source_code = serializers.CharField(source="lot_source.code", read_only=True)
    ecart_kg = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)
    production_projetee_kg = serializers.DecimalField(max_digits=12, decimal_places=2,
                                                      read_only=True)
    perte_signalee_pourcent = serializers.DecimalField(max_digits=5, decimal_places=2,
                                                        read_only=True)
    en_retard = serializers.BooleanField(read_only=True)
    incidents_ouverts = serializers.SerializerMethodField()

    class Meta:
        model = EtapeMultiplication
        fields = ["id", "plan", "plan_numero", "plan_accession",
                  "rang", "generation_semee", "generation_semee_libelle",
                  "generation_produite", "generation_produite_libelle",
                  "quantite_semee_kg", "quantite_attendue_kg", "quantite_recoltee_kg",
                  "surface_ha", "date_semis_prevue", "date_recolte_prevue",
                  "date_semis_reelle", "date_recolte_reelle",
                  "parcelle", "parcelle_code", "multiplicateur", "multiplicateur_nom",
                  "lot_source", "lot_source_code", "lot_produit",
                  "statut", "statut_libelle", "ecart_kg", "production_projetee_kg",
                  "perte_signalee_pourcent", "en_retard", "incidents_ouverts",
                  "remarques"]
        read_only_fields = ["plan", "rang", "generation_semee", "generation_produite",
                            "quantite_semee_kg", "quantite_attendue_kg", "surface_ha"]

    def get_incidents_ouverts(self, etape):
        return sum(1 for incident in etape.incidents.all() if incident.ouvert)


class DemandeSerializer(serializers.ModelSerializer):
    accession_numero = serializers.CharField(source="accession.numero", read_only=True)
    accession_nom = serializers.CharField(source="accession.nom_accession", read_only=True)
    # La filière décide de la suite : une semence se planifie, une culture de
    # rente se vend sur stock. Sans elle, l'écran proposait « Planifier » sur
    # une demande de vanille, pour échouer au clic.
    filiere = serializers.CharField(source="accession.taxon.filiere", read_only=True)
    statut_libelle = serializers.CharField(source="get_statut_display", read_only=True)
    priorite_libelle = serializers.CharField(source="get_priorite_display", read_only=True)
    reste_a_livrer_kg = serializers.DecimalField(max_digits=12, decimal_places=2,
                                                  read_only=True)
    plan_numero = serializers.CharField(source="plan.numero", read_only=True)
    plan_id = serializers.IntegerField(source="plan.id", read_only=True)

    class Meta:
        model = DemandeSemence
        fields = ["id", "numero", "demandeur", "organisme", "telephone", "courriel",
                  "accession", "accession_numero", "accession_nom", "filiere",
                  "quantite_kg", "campagne", "date_livraison_souhaitee", "site",
                  "priorite", "priorite_libelle", "statut", "statut_libelle",
                  "quantite_livree_kg", "reste_a_livrer_kg",
                  "plan_numero", "plan_id", "remarques", "cree_le"]
        read_only_fields = ["numero", "cree_le"]


class PlanSerializer(serializers.ModelSerializer):
    accession_numero = serializers.CharField(source="accession.numero", read_only=True)
    accession_nom = serializers.CharField(source="accession.nom_accession", read_only=True)
    statut_libelle = serializers.CharField(source="get_statut_display", read_only=True)
    demande_numero = serializers.CharField(source="demande.numero", read_only=True)
    responsable_nom = serializers.CharField(source="responsable.__str__", read_only=True)
    etapes = EtapeSerializer(many=True, read_only=True)
    modifiable = serializers.BooleanField(read_only=True)
    besoin_pre_base_kg = serializers.DecimalField(max_digits=12, decimal_places=2,
                                                   read_only=True)
    surface_totale_ha = serializers.DecimalField(max_digits=12, decimal_places=4,
                                                  read_only=True)

    class Meta:
        model = PlanMultiplication
        fields = ["id", "numero", "demande", "demande_numero", "accession",
                  "accession_numero", "accession_nom", "objectif_kg", "campagne",
                  "date_livraison", "facteur_retenu", "statut", "statut_libelle",
                  "responsable", "responsable_nom", "modifiable",
                  "besoin_pre_base_kg", "surface_totale_ha", "etapes", "remarques",
                  "cree_le"]
        read_only_fields = ["numero", "facteur_retenu", "cree_le"]


class PlanListeSerializer(serializers.ModelSerializer):
    """Liste : sans les étapes, qui coûtent une requête par plan."""
    accession_numero = serializers.CharField(source="accession.numero", read_only=True)
    statut_libelle = serializers.CharField(source="get_statut_display", read_only=True)
    demande_numero = serializers.CharField(source="demande.numero", read_only=True)

    class Meta:
        model = PlanMultiplication
        fields = ["id", "numero", "accession", "accession_numero", "objectif_kg",
                  "campagne", "date_livraison", "statut", "statut_libelle",
                  "demande_numero", "facteur_retenu"]


class ParcelleSerializer(serializers.ModelSerializer):
    statut_libelle = serializers.CharField(source="get_statut_display", read_only=True)
    multiplicateur_nom = serializers.CharField(source="multiplicateur.nom", read_only=True)
    site_nom = serializers.CharField(source="site.nom", read_only=True)
    localisee = serializers.BooleanField(read_only=True)
    zone_chemin = serializers.CharField(source="zone.chemin", read_only=True)
    coherente_avec_zone = serializers.BooleanField(read_only=True)
    point = serializers.SerializerMethodField()
    geojson = serializers.SerializerMethodField()
    dernier_releve = serializers.SerializerMethodField()
    releves_hors_parcelle = serializers.SerializerMethodField()
    etapes_en_cours = serializers.SerializerMethodField()
    disponibilite = serializers.SerializerMethodField()
    surface_tracee_ha = serializers.SerializerMethodField()
    # La surface devient facultative quand un contour est tracé : elle se
    # calcule alors depuis le tracé (voir validate).
    surface_ha = serializers.DecimalField(max_digits=10, decimal_places=4,
                                          required=False, min_value=Decimal("0.0001"))

    class Meta:
        model = Parcelle
        fields = ["id", "code", "nom", "site", "site_nom", "multiplicateur",
                  "multiplicateur_nom", "zone", "zone_chemin", "coherente_avec_zone",
                  "region", "district", "commune", "fokontany",
                  "surface_ha", "latitude", "longitude", "contour",
                  "rayon_tolerance_m", "altitude_m", "statut", "statut_libelle",
                  "localisee", "point", "geojson", "dernier_releve",
                  "releves_hors_parcelle", "etapes_en_cours", "disponibilite",
                  "surface_tracee_ha", "remarques"]

    def get_point(self, parcelle):
        point = parcelle.point
        return {"latitude": point[0], "longitude": point[1]} if point else None

    def get_geojson(self, parcelle):
        return geo.en_geojson(parcelle.contour)

    def get_dernier_releve(self, parcelle):
        releve = parcelle.releves.order_by("-date").first()
        if not releve:
            return None
        return {"id": releve.pk, "date": releve.date,
                "stade": releve.get_stade_display(),
                "hors_parcelle": releve.hors_parcelle,
                "distance_m": releve.distance_parcelle_m,
                "agent": str(releve.agent) if releve.agent_id else None}

    def get_releves_hors_parcelle(self, parcelle):
        return parcelle.releves.filter(hors_parcelle=True).count()

    def get_etapes_en_cours(self, parcelle):
        return parcelle.etapes.filter(
            statut__in=[EtapeMultiplication.Statut.PRETE,
                        EtapeMultiplication.Statut.SEMEE,
                        EtapeMultiplication.Statut.EN_CULTURE]).count()

    def validate_zone(self, zone):
        """Une parcelle se rattache au plus fin, pas à une région entière.

        Accepter « Vakinankaratra » rendrait tous les contrôles de position
        inopérants : une région fait des milliers de kilomètres carrés, et
        n'importe quelle coordonnée y tombe.
        """
        if zone and zone.niveau in ("REGION", "DISTRICT"):
            raise serializers.ValidationError(
                f"Choisissez une commune ou un fokontany. "
                f"{zone.get_niveau_display()} est trop large pour situer une "
                "parcelle et rendrait les contrôles de position inutiles.")
        return zone

    def validate_contour(self, valeur):
        if valeur and not geo.contour_valide(valeur):
            raise serializers.ValidationError(
                "Au moins trois points, chacun écrit [latitude, longitude].")
        return valeur

    def get_disponibilite(self, parcelle):
        return parcelle.disponibilite()

    def get_surface_tracee_ha(self, parcelle):
        surface = geo.surface_ha(parcelle.contour)
        return round(surface, 4) if surface else None

    def validate(self, donnees):
        """Un terrain tracé sur la carte apporte sa surface et sa position.

        Celui qui trace n'a pas à recopier ce que le dessin dit déjà : la
        surface se calcule sur le contour, le repère se place en son centre,
        et la commune se déduit du découpage BD100. Chacun reste modifiable —
        une surface déclarée au contrat peut différer du tracé, et c'est
        alors la déclaration qui fait foi.
        """
        contour = donnees.get("contour")
        if contour and geo.contour_valide(contour):
            if not donnees.get("surface_ha") and not getattr(self.instance, "surface_ha", None):
                donnees["surface_ha"] = Decimal(str(round(geo.surface_ha(contour), 4)))
            centre = geo.centre_du_contour(contour)
            if centre and donnees.get("latitude") is None and (
                    self.instance is None or self.instance.latitude is None):
                donnees["latitude"] = Decimal(str(round(centre[0], 6)))
                donnees["longitude"] = Decimal(str(round(centre[1], 6)))
            if centre and not donnees.get("zone") and (
                    self.instance is None or not self.instance.zone_id):
                from apps.referentiels.models import Zone
                zone = Zone.contenant(centre[0], centre[1])
                if zone and zone.niveau not in ("REGION", "DISTRICT"):
                    donnees["zone"] = zone
        if self.instance is None and not donnees.get("surface_ha"):
            raise serializers.ValidationError(
                {"surface_ha": "Indiquez la surface, ou tracez le contour du terrain."})
        return donnees


class ReleveSerializer(serializers.ModelSerializer):
    parcelle_code = serializers.CharField(source="parcelle.code", read_only=True)
    parcelle_nom = serializers.CharField(source="parcelle.nom", read_only=True)
    stade_libelle = serializers.CharField(source="get_stade_display", read_only=True)
    agent_nom = serializers.CharField(source="agent.__str__", read_only=True)
    plan_numero = serializers.CharField(source="etape.plan.numero", read_only=True)

    class Meta:
        model = ReleveTerrain
        fields = ["id", "etape", "parcelle", "parcelle_code", "parcelle_nom", "date",
                  "latitude", "longitude", "precision_m", "stade", "stade_libelle",
                  "etat_culture", "surface_constatee_ha", "observations", "photo",
                  "agent", "agent_nom", "plan_numero",
                  "distance_parcelle_m", "hors_parcelle"]
        read_only_fields = ["agent", "distance_parcelle_m", "hors_parcelle"]

    def validate(self, donnees):
        """La position vient du GPS : une précision énorme veut dire que le
        téléphone n'avait pas de fix, et le relevé ne prouve rien."""
        precision = donnees.get("precision_m")
        if precision is not None and precision > 2000:
            raise serializers.ValidationError({"precision_m": (
                "Précision annoncée supérieure à 2 km : le GPS n'avait pas de "
                "position. Attendez quelques secondes à découvert et reprenez.")})
        return donnees


class IncidentSerializer(serializers.ModelSerializer):
    type_libelle = serializers.CharField(source="get_type_display", read_only=True)
    gravite_libelle = serializers.CharField(source="get_gravite_display", read_only=True)
    statut_libelle = serializers.CharField(source="get_statut_display", read_only=True)
    parcelle_code = serializers.CharField(source="parcelle.code", read_only=True)
    plan_numero = serializers.CharField(source="etape.plan.numero", read_only=True)
    signale_par_nom = serializers.CharField(source="signale_par.__str__", read_only=True)
    ouvert = serializers.BooleanField(read_only=True)

    class Meta:
        model = Incident
        fields = ["id", "etape", "plan_numero", "parcelle", "parcelle_code",
                  "type", "type_libelle", "gravite", "gravite_libelle", "date",
                  "perte_estimee_pourcent", "description", "latitude", "longitude",
                  "photo", "statut", "statut_libelle", "action_corrective",
                  "date_resolution", "signale_par", "signale_par_nom", "ouvert",
                  "cree_le"]
        read_only_fields = ["signale_par", "cree_le"]

    def validate(self, donnees):
        etape = donnees.get("etape", getattr(self.instance, "etape", None))
        parcelle = donnees.get("parcelle", getattr(self.instance, "parcelle", None))
        if not etape and not parcelle:
            raise serializers.ValidationError(
                "Rattachez l'incident à une étape de multiplication ou à une parcelle.")
        statut = donnees.get("statut", getattr(self.instance, "statut", None))
        action = donnees.get("action_corrective",
                             getattr(self.instance, "action_corrective", ""))
        if statut == Incident.Statut.RESOLU and not (action or "").strip():
            raise serializers.ValidationError({"action_corrective": (
                "Dites comment l'incident a été résolu.")})
        return donnees


class ApercuPlanSerializer(serializers.Serializer):
    """Entrée du calcul d'aperçu, avant qu'aucun plan n'existe."""
    accession = serializers.IntegerField()
    objectif_kg = serializers.DecimalField(max_digits=12, decimal_places=2,
                                            min_value=Decimal("0.01"))
    cycles = serializers.IntegerField(required=False, min_value=1, max_value=3)
    pre_base_disponible_kg = serializers.DecimalField(
        max_digits=12, decimal_places=2, required=False, allow_null=True,
        min_value=Decimal("0"))
    date_livraison = serializers.DateField(required=False, allow_null=True)


class SemisSerializer(serializers.Serializer):
    date = serializers.DateField(required=False)
    quantite_kg = serializers.DecimalField(max_digits=12, decimal_places=2,
                                            required=False, allow_null=True,
                                            min_value=Decimal("0.01"))
    lot_source = serializers.IntegerField(required=False, allow_null=True)


class RecolteSerializer(serializers.Serializer):
    date = serializers.DateField(required=False)
    quantite_kg = serializers.DecimalField(max_digits=12, decimal_places=2,
                                            min_value=Decimal("0"))
    emplacement = serializers.IntegerField(required=False, allow_null=True)
    code_lot = serializers.CharField(required=False, allow_blank=True, max_length=50)
