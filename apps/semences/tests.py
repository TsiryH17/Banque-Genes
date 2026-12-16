"""Tests du module semences : calcul de plan, géolocalisation, suivi."""
from datetime import date, timedelta
from decimal import Decimal

from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APITestCase

from apps.conservation.models import Accession, Lot, Mouvement
from apps.core.models import Role, Utilisateur
from apps.referentiels.models import Emplacement, Partenaire, Site, Taxon
from apps.semences import geo
from apps.semences import plan as service_plan
from apps.semences.models import (BaremeMultiplication, DemandeSemence,
                                   EtapeMultiplication, Incident, Parcelle,
                                   PlanMultiplication, ReleveTerrain)


def jeu_de_base():
    """Un riz, une station, un lot de pré-base, un barème."""
    site = Site.objects.create(code="MDG001", nom="Station d'Antsirabe",
                               region="Vakinankaratra")
    emplacement = Emplacement.objects.create(site=site, code="CF1")
    taxon = Taxon.objects.create(genre="Oryza", espece="sativa",
                                 nom_commun="Riz", nom_malgache="Vary")
    accession = Accession.objects.create(
        numero="RIZ-00001", taxon=taxon, nom_accession="Vary lava mena",
        site_detenteur=site, cycle_jours=120)
    lot = Lot.objects.create(accession=accession, code="PB-01", emplacement=emplacement,
                             usage=Lot.Usage.CONSERVATION, quantite=Decimal("80"),
                             unite=Lot.Unite.KG)
    bareme = BaremeMultiplication.objects.create(
        accession=accession, dose_semis_kg_ha=Decimal("60"),
        rendement_kg_ha=Decimal("1000"), taux_perte_pourcent=Decimal("16"),
        duree_cycle_jours=120)
    return {"site": site, "emplacement": emplacement, "taxon": taxon,
            "accession": accession, "lot": lot, "bareme": bareme}


class Geometrie(APITestCase):
    """Les deux seules questions du suivi de parcelle."""

    def test_la_distance_suit_la_realite(self):
        # Antananarivo – Antsirabe : environ 120 km par la route droite.
        metres = geo.distance_m(-18.8792, 47.5079, -19.8659, 47.0333)
        self.assertAlmostEqual(metres / 1000, 120, delta=3)

    def test_un_point_dedans_et_un_point_dehors(self):
        carre = [[-18.90, 47.50], [-18.90, 47.52], [-18.88, 47.52], [-18.88, 47.50]]
        self.assertTrue(geo.dans_contour(carre, -18.89, 47.51))
        self.assertFalse(geo.dans_contour(carre, -18.89, 47.60))

    def test_un_contour_de_deux_points_est_refuse(self):
        """Deux sommets font un segment, pas un champ."""
        self.assertFalse(geo.contour_valide([[-18.9, 47.5], [-18.8, 47.5]]))
        self.assertFalse(geo.dans_contour([[-18.9, 47.5], [-18.8, 47.5]], -18.85, 47.5))

    def test_le_geojson_ferme_l_anneau_et_inverse_l_ordre(self):
        carre = [[-18.90, 47.50], [-18.90, 47.52], [-18.88, 47.51]]
        anneau = geo.en_geojson(carre)["coordinates"][0]
        self.assertEqual(anneau[0], [47.50, -18.90])
        self.assertEqual(anneau[0], anneau[-1])


class CalculDuPlan(APITestCase):
    """Le cœur du module : remonter de la commande à la pré-base."""

    def setUp(self):
        self.jeu = jeu_de_base()

    def test_le_facteur_deduit_le_rendement_et_la_dose(self):
        # 1000 / 60 = 16,67 ; moins 16 % de pertes = 14,00
        self.assertEqual(self.jeu["bareme"].facteur, Decimal("14.00"))

    def test_dix_tonnes_demandent_cinquante_et_un_kilos_de_pre_base(self):
        """L'exemple qui a motivé le module : 10 t à partir de presque rien."""
        etapes = service_plan.calculer(Decimal("10000"), self.jeu["bareme"], cycles=2)
        self.assertEqual(len(etapes), 2)
        # 10 000 / 14 = 714,29 kg de base à semer ; 714,29 / 14 = 51,03 kg de pré-base.
        self.assertEqual(etapes[1]["quantite_semee_kg"], Decimal("714.29"))
        self.assertEqual(etapes[0]["quantite_semee_kg"], Decimal("51.03"))
        self.assertEqual(etapes[0]["generation_semee"], "PRE_BASE")
        self.assertEqual(etapes[0]["generation_produite"], "BASE")
        self.assertEqual(etapes[1]["generation_produite"], "CERTIFIEE")

    def test_le_dernier_rang_vise_l_objectif_exact(self):
        """Afficher 10 012 kg là où 10 000 sont commandés sèmerait le doute."""
        etapes = service_plan.calculer(Decimal("10000"), self.jeu["bareme"], cycles=2)
        self.assertEqual(etapes[-1]["quantite_attendue_kg"], Decimal("10000.00"))

    def test_la_surface_vient_de_la_dose_de_semis(self):
        etapes = service_plan.calculer(Decimal("10000"), self.jeu["bareme"], cycles=2)
        # 714,29 kg à 60 kg/ha = 11,9048 ha
        self.assertEqual(etapes[1]["surface_ha"], Decimal("11.9048"))
        self.assertEqual(etapes[0]["surface_ha"], Decimal("0.8505"))

    def test_un_cycle_suffit_quand_la_pre_base_abonde(self):
        """80 kg en chambre froide, 1 000 kg demandés : une seule culture."""
        etapes = service_plan.calculer(Decimal("1000"), self.jeu["bareme"],
                                       pre_base_disponible_kg=Decimal("80"))
        self.assertEqual(len(etapes), 1)

    def test_un_troisieme_cycle_s_ajoute_quand_la_pre_base_manque(self):
        etapes = service_plan.calculer(Decimal("500000"), self.jeu["bareme"],
                                       pre_base_disponible_kg=Decimal("2"))
        self.assertEqual(len(etapes), 3)
        self.assertEqual(etapes[2]["generation_produite"], "COMMERCIALE")

    def test_le_calendrier_remonte_de_la_livraison(self):
        livraison = date(2028, 6, 30)
        etapes = service_plan.calculer(Decimal("10000"), self.jeu["bareme"],
                                       cycles=2, date_livraison=livraison)
        # 45 jours de conditionnement avant la livraison.
        self.assertEqual(etapes[1]["date_recolte_prevue"], date(2028, 5, 16))
        self.assertEqual(etapes[1]["date_semis_prevue"], date(2028, 1, 17))
        # 21 jours entre une récolte et le semis suivant.
        self.assertEqual(etapes[0]["date_recolte_prevue"], date(2027, 12, 27))
        self.assertTrue(etapes[0]["date_semis_prevue"] < etapes[0]["date_recolte_prevue"])

    def test_un_bareme_qui_fait_perdre_de_la_semence_est_refuse(self):
        bareme = BaremeMultiplication(dose_semis_kg_ha=Decimal("100"),
                                      rendement_kg_ha=Decimal("110"),
                                      taux_perte_pourcent=Decimal("20"))
        # 110/100 = 1,1 ; moins 20 % = 0,88 : semer ferait perdre du stock.
        with self.assertRaises(ValueError):
            service_plan.calculer(Decimal("1000"), bareme, cycles=2)

    def test_l_apercu_dit_si_la_pre_base_suffit(self):
        resultat = service_plan.apercu(self.jeu["accession"], Decimal("10000"),
                                       cycles=2, pre_base_disponible_kg=Decimal("80"))
        self.assertTrue(resultat["possible"])
        self.assertEqual(resultat["besoin_pre_base_kg"], "51.03")
        self.assertTrue(resultat["pre_base_suffisante"])

    def test_l_apercu_refuse_sans_bareme(self):
        autre = Accession.objects.create(
            numero="MAIS-00001", taxon=Taxon.objects.create(
                genre="Zea", espece="mays", nom_commun="Maïs"),
            site_detenteur=self.jeu["site"])
        resultat = service_plan.apercu(autre, Decimal("1000"))
        self.assertFalse(resultat["possible"])
        self.assertIn("barème", resultat["motif"])

    def test_le_bareme_du_taxon_sert_de_defaut(self):
        """Une variété sans barème propre hérite de celui de son espèce."""
        autre = Accession.objects.create(
            numero="RIZ-00002", taxon=self.jeu["taxon"],
            site_detenteur=self.jeu["site"])
        self.assertIsNone(BaremeMultiplication.pour(autre))
        BaremeMultiplication.objects.create(
            taxon=self.jeu["taxon"], dose_semis_kg_ha=Decimal("70"),
            rendement_kg_ha=Decimal("900"))
        bareme = BaremeMultiplication.pour(autre)
        self.assertIsNotNone(bareme)
        self.assertEqual(bareme.taxon_id, self.jeu["taxon"].pk)
        # L'accession qui a son propre barème garde le sien.
        self.assertEqual(BaremeMultiplication.pour(self.jeu["accession"]).pk,
                         self.jeu["bareme"].pk)


class ProjectionEtAlertes(APITestCase):
    """Voir le déficit des mois avant la livraison."""

    def setUp(self):
        self.jeu = jeu_de_base()
        self.plan = PlanMultiplication.objects.create(
            accession=self.jeu["accession"], objectif_kg=Decimal("10000"),
            campagne="2028", date_livraison=date(2028, 6, 30))
        service_plan.construire(self.plan, cycles=2)
        self.plan.statut = PlanMultiplication.Statut.EN_COURS
        self.plan.save()

    def test_sans_incident_la_projection_atteint_l_objectif(self):
        etat = service_plan.projection(self.plan)
        self.assertEqual(Decimal(etat["projection_kg"]), Decimal("10000.00"))
        self.assertEqual(etat["alerte"], "")

    def test_un_cyclone_au_premier_rang_fait_chuter_l_objectif(self):
        """Une perte au rang 1 se propage : le rang 2 n'aura pas de quoi semer."""
        rang1 = self.plan.etapes.get(rang=1)
        rang1.statut = EtapeMultiplication.Statut.EN_CULTURE
        rang1.save()
        Incident.objects.create(
            etape=rang1, type=Incident.Type.CYCLONE,
            gravite=Incident.Gravite.CRITIQUE,
            perte_estimee_pourcent=Decimal("60"),
            description="Cyclone, parcelle versée à 60 %.")
        etat = service_plan.projection(self.plan)
        self.assertLess(Decimal(etat["projection_kg"]), Decimal("5000"))
        self.assertIn("Objectif menacé", etat["alerte"])

    def test_une_recolte_faible_limite_le_rang_suivant(self):
        rang1 = self.plan.etapes.get(rang=1)
        rang1.quantite_recoltee_kg = Decimal("300")   # 714 attendus
        rang1.statut = EtapeMultiplication.Statut.RECOLTEE
        rang1.save()
        etat = service_plan.projection(self.plan)
        # 300 kg semés au rang 2 au lieu de 714 : environ 42 % de l'objectif.
        self.assertLess(Decimal(etat["taux_couverture"]), Decimal("45"))
        self.assertGreater(Decimal(etat["deficit_kg"]), Decimal("5000"))

    def test_l_alerte_de_deficit_remonte_dans_la_liste(self):
        rang1 = self.plan.etapes.get(rang=1)
        rang1.quantite_recoltee_kg = Decimal("100")
        rang1.statut = EtapeMultiplication.Statut.RECOLTEE
        rang1.save()
        from apps.semences import alertes
        resultat = alertes.toutes()
        types = [alerte["type"] for alerte in resultat["alertes"]]
        self.assertIn("DEFICIT_PREVISIONNEL", types)
        self.assertGreaterEqual(resultat["critiques"], 1)

    def test_un_plan_engage_ne_se_recalcule_plus(self):
        with self.assertRaises(ValueError):
            service_plan.construire(self.plan, cycles=3)


class SuiviDeTerrain(APITestCase):
    """Cultive-t-on là où c'est déclaré ?"""

    def setUp(self):
        self.jeu = jeu_de_base()
        self.agent = Utilisateur.objects.create_user(
            "rakoto", password="motdepasse-long", role=Role.TECHNICIEN,
            first_name="Jean", last_name="Rakoto")
        self.producteur = Partenaire.objects.create(
            nom="Coopérative Soafaniry", type=Partenaire.Type.PRODUCTEUR)
        self.parcelle = Parcelle.objects.create(
            code="P-001", nom="Ambohibary bas-fond", surface_ha=Decimal("2.5"),
            multiplicateur=self.producteur, commune="Ambohibary",
            latitude=Decimal("-19.86590"), longitude=Decimal("47.03330"),
            rayon_tolerance_m=300)

    def test_un_releve_sur_place_est_accepte(self):
        self.client.force_authenticate(self.agent)
        reponse = self.client.post("/api/releves/", {
            "parcelle": self.parcelle.pk, "latitude": "-19.86600",
            "longitude": "47.03340", "precision_m": 12, "stade": "LEVEE",
            "observations": "Levée homogène."}, format="json")
        self.assertEqual(reponse.status_code, 201)
        self.assertFalse(reponse.data["hors_parcelle"])
        self.assertLess(reponse.data["distance_parcelle_m"], 50)

    def test_un_releve_a_cinq_kilometres_est_signale(self):
        """Le cas visé : la culture n'est pas sur la parcelle déclarée."""
        self.client.force_authenticate(self.agent)
        reponse = self.client.post("/api/releves/", {
            "parcelle": self.parcelle.pk, "latitude": "-19.91000",
            "longitude": "47.03330", "precision_m": 10, "stade": "VEGETATIF"},
            format="json")
        self.assertEqual(reponse.status_code, 201)
        self.assertTrue(reponse.data["hors_parcelle"])
        self.assertGreater(reponse.data["distance_parcelle_m"], 4000)

    def test_le_contour_prime_sur_le_rayon(self):
        self.parcelle.contour = [[-19.8660, 47.0330], [-19.8660, 47.0340],
                                 [-19.8650, 47.0340], [-19.8650, 47.0330]]
        self.parcelle.save()
        # À 120 m du centre, donc dans le rayon de 300 m, mais hors du contour.
        self.assertFalse(self.parcelle.contient(Decimal("-19.8670"),
                                                Decimal("47.0335")))
        self.assertTrue(self.parcelle.contient(Decimal("-19.8655"),
                                               Decimal("47.0335")))

    def test_une_parcelle_sans_position_ne_permet_pas_d_accuser(self):
        """Faute de coordonnées, on ne confirme ni n'accuse : on signale le manque."""
        aveugle = Parcelle.objects.create(code="P-002", nom="Sans position",
                                          surface_ha=Decimal("1"))
        self.assertIsNone(aveugle.contient(Decimal("-19.9"), Decimal("47.0")))
        self.client.force_authenticate(self.agent)
        reponse = self.client.post("/api/releves/", {
            "parcelle": aveugle.pk, "latitude": "-19.90000",
            "longitude": "47.00000", "stade": "SEMIS"}, format="json")
        self.assertEqual(reponse.status_code, 201)
        self.assertFalse(reponse.data["hors_parcelle"])

    def test_un_releve_hors_parcelle_ouvre_un_incident(self):
        plan = PlanMultiplication.objects.create(
            accession=self.jeu["accession"], objectif_kg=Decimal("5000"),
            campagne="2028")
        service_plan.construire(plan, cycles=2)
        etape = plan.etapes.get(rang=1)
        etape.parcelle = self.parcelle
        etape.save()
        self.client.force_authenticate(self.agent)
        self.client.post("/api/releves/", {
            "parcelle": self.parcelle.pk, "etape": etape.pk,
            "latitude": "-19.95000", "longitude": "47.03330", "stade": "VEGETATIF"},
            format="json")
        incident = Incident.objects.filter(type=Incident.Type.HORS_PARCELLE).first()
        self.assertIsNotNone(incident)
        self.assertEqual(incident.gravite, Incident.Gravite.GRAVE)
        self.assertEqual(incident.etape_id, etape.pk)

    def test_un_gps_sans_fix_est_refuse(self):
        self.client.force_authenticate(self.agent)
        reponse = self.client.post("/api/releves/", {
            "parcelle": self.parcelle.pk, "latitude": "-19.86600",
            "longitude": "47.03340", "precision_m": 25000, "stade": "LEVEE"},
            format="json")
        self.assertEqual(reponse.status_code, 400)

    def test_un_releve_ne_se_modifie_pas(self):
        """Un constat daté se corrige en en faisant un autre."""
        releve = ReleveTerrain.objects.create(
            parcelle=self.parcelle, latitude=Decimal("-19.95000"),
            longitude=Decimal("47.03330"), agent=self.agent)
        self.client.force_authenticate(self.agent)
        reponse = self.client.patch(f"/api/releves/{releve.pk}/",
                                    {"latitude": "-19.86600"}, format="json")
        self.assertEqual(reponse.status_code, 405)

    def test_la_parcelle_refuse_une_etape_trop_grande(self):
        from django.core.exceptions import ValidationError
        plan = PlanMultiplication.objects.create(
            accession=self.jeu["accession"], objectif_kg=Decimal("10000"),
            campagne="2028")
        service_plan.construire(plan, cycles=2)
        etape = plan.etapes.get(rang=2)      # 11,9 ha sur une parcelle de 2,5 ha
        etape.parcelle = self.parcelle
        with self.assertRaises(ValidationError):
            etape.full_clean()


class ParcoursComplet(APITestCase):
    """De la demande reçue à la récolte, par l'API."""

    def setUp(self):
        self.jeu = jeu_de_base()
        self.curateur = Utilisateur.objects.create_user(
            "ravelo", password="motdepasse-long", role=Role.CURATEUR)
        self.parcelle = Parcelle.objects.create(
            code="P-010", nom="Parcelle station", surface_ha=Decimal("20"),
            site=self.jeu["site"], latitude=Decimal("-19.86590"),
            longitude=Decimal("47.03330"))
        self.client.force_authenticate(self.curateur)

    def test_une_demande_se_planifie_et_se_cultive(self):
        demande = self.client.post("/api/demandes-semence/", {
            "demandeur": "Direction régionale Vakinankaratra",
            "organisme": "FOFIFA", "accession": self.jeu["accession"].pk,
            "quantite_kg": "10000", "campagne": "2028",
            "date_livraison_souhaitee": "2028-06-30"}, format="json")
        self.assertEqual(demande.status_code, 201, demande.data)
        self.assertTrue(demande.data["numero"].startswith("DS-2028-"))

        plan = self.client.post(f"/api/demandes-semence/{demande.data['id']}/planifier/",
                                {"cycles": 2}, format="json")
        self.assertEqual(plan.status_code, 201, plan.data)
        self.assertEqual(len(plan.data["etapes"]), 2)
        self.assertEqual(Decimal(plan.data["besoin_pre_base_kg"]), Decimal("51.03"))

        # Deux plans pour une même demande : refusé.
        doublon = self.client.post(
            f"/api/demandes-semence/{demande.data['id']}/planifier/", {}, format="json")
        self.assertEqual(doublon.status_code, 400)

        valide = self.client.post(f"/api/plans/{plan.data['id']}/valider/", {},
                                  format="json")
        self.assertEqual(valide.status_code, 200)

        rang1 = plan.data["etapes"][0]["id"]
        self.client.patch(f"/api/etapes/{rang1}/",
                          {"parcelle": self.parcelle.pk}, format="json")
        semis = self.client.post(f"/api/etapes/{rang1}/semer/", {
            "lot_source": self.jeu["lot"].pk}, format="json")
        self.assertEqual(semis.status_code, 200, semis.data)

        # La semence est sortie du stock, et le mouvement dit où elle va.
        self.jeu["lot"].refresh_from_db()
        self.assertEqual(self.jeu["lot"].quantite, Decimal("28.97"))   # 80 − 51,03
        mouvement = Mouvement.objects.get(etape_id=rang1)
        self.assertEqual(mouvement.type, Mouvement.Type.SORTIE)
        self.assertEqual(mouvement.destination, "P-010")
        self.assertEqual(mouvement.solde_apres, Decimal("28.97"))
        self.assertTrue(mouvement.justifie)

        # Un second semis sur la même étape est refusé.
        self.assertEqual(
            self.client.post(f"/api/etapes/{rang1}/semer/", {}, format="json").status_code,
            400)

        recolte = self.client.post(f"/api/etapes/{rang1}/recolter/", {
            "quantite_kg": "700", "emplacement": self.jeu["emplacement"].pk},
            format="json")
        self.assertEqual(recolte.status_code, 200, recolte.data)
        nouveau = Lot.objects.get(pk=recolte.data["lot"])
        self.assertEqual(nouveau.usage, Lot.Usage.MULTIPLICATION)
        self.assertEqual(nouveau.quantite, Decimal("700"))

    def test_une_recolte_sans_semis_est_refusee(self):
        plan = PlanMultiplication.objects.create(
            accession=self.jeu["accession"], objectif_kg=Decimal("1000"),
            campagne="2028")
        service_plan.construire(plan, cycles=1)
        etape = plan.etapes.first()
        reponse = self.client.post(f"/api/etapes/{etape.pk}/recolter/",
                                   {"quantite_kg": "900"}, format="json")
        self.assertEqual(reponse.status_code, 400)

    def test_le_semis_refuse_un_lot_d_une_autre_accession(self):
        autre_taxon = Taxon.objects.create(genre="Zea", espece="mays", nom_commun="Maïs")
        autre = Accession.objects.create(numero="MAIS-00009", taxon=autre_taxon,
                                         site_detenteur=self.jeu["site"])
        lot_etranger = Lot.objects.create(
            accession=autre, code="M-01", emplacement=self.jeu["emplacement"],
            quantite=Decimal("100"), unite=Lot.Unite.KG)
        plan = PlanMultiplication.objects.create(
            accession=self.jeu["accession"], objectif_kg=Decimal("1000"),
            campagne="2028")
        service_plan.construire(plan, cycles=1)
        etape = plan.etapes.first()
        reponse = self.client.post(f"/api/etapes/{etape.pk}/semer/",
                                   {"lot_source": lot_etranger.pk}, format="json")
        self.assertEqual(reponse.status_code, 400)
        self.assertIn("lot_source", reponse.data)

    def test_l_apercu_ne_cree_rien(self):
        reponse = self.client.post("/api/plans/apercu/", {
            "accession": self.jeu["accession"].pk, "objectif_kg": "10000",
            "cycles": 2}, format="json")
        self.assertEqual(reponse.status_code, 200)
        self.assertTrue(reponse.data["possible"])
        self.assertEqual(reponse.data["stock_pre_base_kg"], "80.00")
        self.assertEqual(PlanMultiplication.objects.count(), 0)

    def test_le_technicien_ne_valide_pas_un_plan(self):
        technicien = Utilisateur.objects.create_user(
            "tech", password="motdepasse-long", role=Role.TECHNICIEN)
        plan = PlanMultiplication.objects.create(
            accession=self.jeu["accession"], objectif_kg=Decimal("1000"),
            campagne="2028")
        service_plan.construire(plan, cycles=1)
        self.client.force_authenticate(technicien)
        self.assertEqual(
            self.client.post(f"/api/plans/{plan.pk}/valider/", {},
                             format="json").status_code, 403)


class TracabiliteDuStock(APITestCase):
    """Qui a sorti quoi, et ce qui ne se justifie pas."""

    def setUp(self):
        self.jeu = jeu_de_base()
        self.curateur = Utilisateur.objects.create_user(
            "curateur", password="motdepasse-long", role=Role.CURATEUR,
            first_name="Hery", last_name="Randria")
        self.client.force_authenticate(self.curateur)

    def test_modifier_la_quantite_sans_motif_est_refuse(self):
        """La faille : corriger le champ « quantité » ne laissait aucune trace."""
        reponse = self.client.patch(f"/api/lots/{self.jeu['lot'].pk}/",
                                    {"quantite": "40"}, format="json")
        self.assertEqual(reponse.status_code, 400)
        self.assertIn("motif_ajustement", reponse.data)
        self.jeu["lot"].refresh_from_db()
        self.assertEqual(self.jeu["lot"].quantite, Decimal("80"))

    def test_un_ajustement_motive_laisse_une_ligne_au_journal(self):
        reponse = self.client.patch(
            f"/api/lots/{self.jeu['lot'].pk}/",
            {"quantite": "40", "motif_ajustement": "Inventaire du 10/12 : écart constaté"},
            format="json")
        self.assertEqual(reponse.status_code, 200, reponse.data)
        self.jeu["lot"].refresh_from_db()
        self.assertEqual(self.jeu["lot"].quantite, Decimal("40"))
        mouvement = Mouvement.objects.get(type=Mouvement.Type.AJUSTEMENT)
        self.assertEqual(mouvement.quantite, Decimal("-40"))
        self.assertEqual(mouvement.solde_apres, Decimal("40"))
        self.assertEqual(mouvement.utilisateur_id, self.curateur.pk)

    def test_le_journal_isole_les_sorties_non_justifiees(self):
        # Une sortie documentée, une sortie nue créée directement en base
        # (c'est le genre de ligne qu'un ancien import a pu laisser).
        self.jeu["lot"].sortir(Decimal("5"), "Demande de recherche",
                               utilisateur=self.curateur, reference="DR-2026-012")
        Mouvement.objects.create(lot=self.jeu["lot"], type=Mouvement.Type.SORTIE,
                                 quantite=Decimal("3"), motif="Sortie")
        reponse = self.client.get("/api/mouvements/?non_justifies=1")
        self.assertEqual(reponse.data["count"], 1)
        self.assertEqual(Decimal(reponse.data["results"][0]["quantite"]), Decimal("3"))
        self.assertEqual(reponse.data["results"][0]["agent_nom"], "— non identifié —")

    def test_la_synthese_compte_les_sorties_par_agent(self):
        self.jeu["lot"].sortir(Decimal("5"), "Demande", utilisateur=self.curateur,
                               reference="DR-1")
        self.jeu["lot"].sortir(Decimal("2"), "Demande", utilisateur=self.curateur,
                               reference="DR-2")
        reponse = self.client.get("/api/tracabilite/")
        self.assertEqual(reponse.data["sorties"], 2)
        ligne = next(l for l in reponse.data["par_agent"] if l["id"] == self.curateur.pk)
        self.assertEqual(ligne["sorties"], 2)
        self.assertEqual(ligne["nom"], "Hery Randria")

    def test_l_export_du_journal_est_un_csv(self):
        self.jeu["lot"].sortir(Decimal("5"), "Demande", utilisateur=self.curateur,
                               reference="DR-1")
        reponse = self.client.get("/api/mouvements/export/")
        self.assertEqual(reponse.status_code, 200)
        self.assertIn("text/csv", reponse["Content-Type"])
        contenu = reponse.content.decode("utf-8")
        self.assertIn("DR-1", contenu)
        self.assertIn("solde_apres", contenu)
