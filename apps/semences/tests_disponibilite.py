"""Terrains tracés sur la carte, et disponibilité des parcelles."""
from datetime import date, timedelta
from decimal import Decimal

from rest_framework.test import APITestCase

from apps.core.models import Role, Utilisateur
from apps.referentiels.models import NiveauAdministratif, Zone
from apps.semences import geo
from apps.semences import plan as service_plan
from apps.semences.models import EtapeMultiplication, Parcelle, PlanMultiplication
from apps.semences.tests import jeu_de_base

# Un carré d'environ 200 m de côté près d'Antsirabe.
CARRE = [[-19.8660, 47.0320], [-19.8660, 47.0339], [-19.8642, 47.0339],
         [-19.8642, 47.0320]]


class SurfaceDuTrace(APITestCase):
    def test_un_carre_d_un_hectare(self):
        # 100 m de côté : 0,0009° de latitude, et en longitude 100 m / cos(lat).
        cote_lat = 100 / 111_195
        cote_lon = 100 / (111_195 * 0.94049)
        carre = [[-19.8, 47.0], [-19.8, 47.0 + cote_lon],
                 [-19.8 + cote_lat, 47.0 + cote_lon], [-19.8 + cote_lat, 47.0]]
        self.assertAlmostEqual(geo.surface_ha(carre), 1.0, delta=0.01)

    def test_le_sens_du_trace_ne_change_rien(self):
        self.assertAlmostEqual(geo.surface_ha(CARRE), geo.surface_ha(CARRE[::-1]), places=6)

    def test_un_trace_invalide_n_a_pas_de_surface(self):
        self.assertIsNone(geo.surface_ha([[-19.8, 47.0], [-19.8, 47.1]]))


class CreationDepuisUnTrace(APITestCase):
    def setUp(self):
        self.agent = Utilisateur.objects.create_user(
            "rakoto", password="motdepasse-long", role=Role.TECHNICIEN)
        self.client.force_authenticate(self.agent)
        region = Zone.objects.create(code="R", nom="Vakinankaratra",
                                     niveau=NiveauAdministratif.REGION,
                                     contour=[[[-20.5, 46.5], [-20.5, 47.5],
                                               [-19.5, 47.5], [-19.5, 46.5]]])
        district = Zone.objects.create(code="D", nom="Antsirabe II", parent=region,
                                       niveau=NiveauAdministratif.DISTRICT,
                                       contour=region.contour)
        self.commune = Zone.objects.create(code="C", nom="Ambohibary", parent=district,
                                           niveau=NiveauAdministratif.COMMUNE,
                                           contour=[[[-20.0, 46.9], [-20.0, 47.2],
                                                     [-19.7, 47.2], [-19.7, 46.9]]])

    def test_le_trace_suffit_a_creer_la_parcelle(self):
        reponse = self.client.post("/api/parcelles/", {
            "code": "P-100", "nom": "Bas-fond tracé", "contour": CARRE}, format="json")
        self.assertEqual(reponse.status_code, 201, reponse.data)
        parcelle = Parcelle.objects.get(code="P-100")
        self.assertAlmostEqual(float(parcelle.surface_ha), geo.surface_ha(CARRE), places=3)
        self.assertIsNotNone(parcelle.latitude)
        # La commune se déduit du découpage, et remplit les libellés.
        self.assertEqual(parcelle.zone, self.commune)
        self.assertEqual(parcelle.commune, "Ambohibary")
        self.assertEqual(parcelle.region, "Vakinankaratra")

    def test_une_surface_declaree_l_emporte_sur_le_trace(self):
        reponse = self.client.post("/api/parcelles/", {
            "code": "P-101", "nom": "Au contrat", "contour": CARRE,
            "surface_ha": "5"}, format="json")
        self.assertEqual(reponse.status_code, 201, reponse.data)
        self.assertEqual(reponse.data["surface_ha"], "5.0000")
        self.assertAlmostEqual(reponse.data["surface_tracee_ha"], geo.surface_ha(CARRE), places=3)

    def test_sans_trace_ni_surface_la_creation_est_refusee(self):
        reponse = self.client.post("/api/parcelles/", {
            "code": "P-102", "nom": "Rien"}, format="json")
        self.assertEqual(reponse.status_code, 400)
        self.assertIn("surface_ha", reponse.data)

    def test_tracer_le_contour_d_une_parcelle_existante(self):
        parcelle = Parcelle.objects.create(code="P-103", nom="Ancienne",
                                           surface_ha=Decimal("4"))
        reponse = self.client.patch(f"/api/parcelles/{parcelle.pk}/",
                                    {"contour": CARRE}, format="json")
        self.assertEqual(reponse.status_code, 200, reponse.data)
        parcelle.refresh_from_db()
        self.assertEqual(len(parcelle.contour), 4)
        # La surface du contrat n'est pas écrasée par le tracé.
        self.assertEqual(parcelle.surface_ha, Decimal("4"))
        self.assertTrue(parcelle.localisee)

    def test_la_zone_d_un_point_se_demande(self):
        reponse = self.client.get("/api/zones/contenant/",
                                  {"latitude": -19.865, "longitude": 47.033})
        self.assertEqual(reponse.data["zone"]["nom"], "Ambohibary")
        reponse = self.client.get("/api/zones/contenant/", {"latitude": -5, "longitude": 10})
        self.assertIsNone(reponse.data["zone"])


class Disponibilite(APITestCase):
    def setUp(self):
        self.jeu = jeu_de_base()
        self.parcelle = Parcelle.objects.create(
            code="P-200", nom="Terrain", surface_ha=Decimal("20"),
            latitude=Decimal("-19.86"), longitude=Decimal("47.03"))
        self.plan = PlanMultiplication.objects.create(
            accession=self.jeu["accession"], objectif_kg=Decimal("5000"), campagne="2028")
        service_plan.construire(self.plan, cycles=2)
        self.etape = self.plan.etapes.get(rang=1)
        self.aujourdhui = date.today()

    def occuper(self, debut, fin, statut=EtapeMultiplication.Statut.A_PLANIFIER):
        EtapeMultiplication.objects.filter(pk=self.etape.pk).update(
            parcelle=self.parcelle, date_semis_prevue=debut,
            date_recolte_prevue=fin, statut=statut)

    def test_sans_rang_la_parcelle_est_libre(self):
        self.assertEqual(self.parcelle.disponibilite()["code"], "LIBRE")

    def test_un_rang_futur_reserve_la_parcelle(self):
        debut = self.aujourdhui + timedelta(days=60)
        self.occuper(debut, debut + timedelta(days=120))
        dispo = self.parcelle.disponibilite()
        self.assertEqual(dispo["code"], "RESERVEE")
        self.assertEqual(dispo["a_partir_du"], debut)

    def test_un_rang_en_cours_occupe_la_parcelle_jusqu_a_sa_recolte(self):
        fin = self.aujourdhui + timedelta(days=40)
        self.occuper(self.aujourdhui - timedelta(days=80), fin,
                     EtapeMultiplication.Statut.EN_CULTURE)
        dispo = self.parcelle.disponibilite()
        self.assertEqual(dispo["code"], "OCCUPEE")
        self.assertEqual(dispo["jusqu_au"], fin)
        self.assertIn(self.plan.numero, dispo["libelle"])

    def test_un_rang_sans_date_occupe_par_prudence(self):
        self.occuper(None, None)
        self.assertEqual(self.parcelle.disponibilite()["code"], "OCCUPEE")

    def test_un_rang_recolte_libere_la_parcelle(self):
        self.occuper(self.aujourdhui - timedelta(days=200),
                     self.aujourdhui - timedelta(days=10), EtapeMultiplication.Statut.RECOLTEE)
        self.assertEqual(self.parcelle.disponibilite()["code"], "LIBRE")

    def test_une_parcelle_en_repos_est_indisponible(self):
        self.parcelle.statut = Parcelle.Statut.REPOS
        self.parcelle.save()
        self.assertEqual(self.parcelle.disponibilite()["code"], "INDISPONIBLE")

    def test_le_filtre_ne_garde_que_les_parcelles_libres_aujourd_hui(self):
        agent = Utilisateur.objects.create_user("t", password="motdepasse-long",
                                                role=Role.TECHNICIEN)
        self.client.force_authenticate(agent)
        Parcelle.objects.create(code="P-201", nom="Autre", surface_ha=Decimal("3"))
        self.occuper(self.aujourdhui - timedelta(days=10), self.aujourdhui + timedelta(days=90),
                     EtapeMultiplication.Statut.SEMEE)
        codes = [p["code"] for p in
                 self.client.get("/api/parcelles/", {"disponibles": 1}).data["results"]]
        self.assertEqual(codes, ["P-201"])
        carte = self.client.get("/api/parcelles/carte/").data["parcelles"]
        occupee = next(p for p in carte if p["code"] == "P-200")
        self.assertEqual(occupee["disponibilite"]["code"], "OCCUPEE")
