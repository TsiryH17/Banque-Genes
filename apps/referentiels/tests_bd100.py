"""Lecture du BD100 et rattachement des parcelles au découpage."""
import json
import pathlib
import tempfile
from decimal import Decimal
from io import StringIO

from django.core.management import CommandError, call_command
from django.test import TestCase
from rest_framework.test import APITestCase

from apps.core.models import Role, Utilisateur
from apps.referentiels import bd100
from apps.referentiels.models import NiveauAdministratif, Zone
from apps.semences.models import Parcelle


def ecrire_geojson(entites):
    """Écrit un GeoJSON temporaire et renvoie son chemin."""
    fichier = tempfile.NamedTemporaryFile(suffix=".geojson", delete=False,
                                          mode="w", encoding="utf-8")
    json.dump({"type": "FeatureCollection", "features": entites}, fichier)
    fichier.close()
    return fichier.name


def boite(latitude, longitude, demi=0.1, **proprietes):
    anneau = [[longitude - demi, latitude - demi], [longitude + demi, latitude - demi],
              [longitude + demi, latitude + demi], [longitude - demi, latitude + demi],
              [longitude - demi, latitude - demi]]
    return {"type": "Feature", "properties": proprietes,
            "geometry": {"type": "Polygon", "coordinates": [anneau]}}


class LectureDuFichier(TestCase):
    """Les deux formats, et les colonnes qui changent de nom."""

    def test_le_geojson_se_lit_en_latitude_longitude(self):
        """Le GeoJSON écrit (lon, lat) ; tout le reste du code lit (lat, lon)."""
        chemin = ecrire_geojson([boite(-19.0, 47.0, NOM="Betafo")])
        proprietes, anneaux = next(iter(bd100.lire(chemin)))
        self.assertEqual(proprietes["NOM"], "Betafo")
        self.assertEqual(anneaux[0][0], [-19.1, 46.9])

    def test_un_multipolygone_donne_plusieurs_anneaux(self):
        une = boite(-19.0, 47.0)["geometry"]["coordinates"]
        autre = boite(-18.0, 46.0)["geometry"]["coordinates"]
        entite = {"type": "Feature", "properties": {"NOM": "Deux morceaux"},
                  "geometry": {"type": "MultiPolygon", "coordinates": [une, autre]}}
        _, anneaux = next(iter(bd100.lire(ecrire_geojson([entite]))))
        self.assertEqual(len(anneaux), 2)

    def test_une_geometrie_lineaire_est_ignoree(self):
        """Une couche de routes n'a pas de contour : zéro anneau, pas d'erreur."""
        entite = {"type": "Feature", "properties": {"NOM": "RN7"},
                  "geometry": {"type": "LineString",
                               "coordinates": [[47, -19], [47.1, -19.1]]}}
        _, anneaux = next(iter(bd100.lire(ecrire_geojson([entite]))))
        self.assertEqual(anneaux, [])

    def test_le_nom_se_trouve_sous_differents_intitules(self):
        for colonne in ["NOM", "ADM3_FR", "Commune", "name"]:
            proprietes = {colonne: "Ambohibary"}
            self.assertEqual(
                bd100.premier_champ(proprietes, bd100.CHAMPS_NOM), "Ambohibary")

    def test_une_colonne_imposee_prime(self):
        proprietes = {"NOM": "mauvais", "MON_CHAMP": "bon"}
        self.assertEqual(
            bd100.premier_champ(proprietes, bd100.CHAMPS_NOM, "MON_CHAMP"), "bon")

    def test_un_format_inconnu_est_refuse_avec_une_raison(self):
        fichier = tempfile.NamedTemporaryFile(suffix=".kml", delete=False)
        fichier.close()
        with self.assertRaises(bd100.BD100Illisible) as contexte:
            list(bd100.lire(fichier.name))
        self.assertIn(".shp", str(contexte.exception))

    def test_un_fichier_absent_le_dit(self):
        with self.assertRaises(bd100.BD100Illisible):
            list(bd100.lire("/introuvable/communes.shp"))

    def test_la_simplification_garde_la_forme(self):
        """Un contour dense se réduit sans que le point central en sorte."""
        dense = []
        for pas in range(200):
            dense.append([-19 + 0.2 * pas / 200, 47])
        dense += [[-18.8, 47.2], [-19, 47.2], [-19, 47]]
        allege = bd100.simplifier(dense)
        self.assertLess(len(allege), len(dense) / 4)
        from apps.semences.geo import dans_contour
        self.assertEqual(dans_contour(dense, -18.95, 47.1),
                         dans_contour(allege, -18.95, 47.1))

    def test_un_contour_court_n_est_pas_touche(self):
        triangle = [[-19, 47], [-18.9, 47], [-18.95, 47.1]]
        self.assertEqual(bd100.simplifier(triangle), triangle)


class ImportDuDecoupage(TestCase):
    """La commande, et la hiérarchie qu'elle reconstruit."""

    def test_l_import_cree_la_hierarchie(self):
        regions = ecrire_geojson([boite(-19.0, 47.0, 1.0, NOM="Vakinankaratra")])
        communes = ecrire_geojson([
            boite(-19.0, 47.0, 0.1, NOM="Ambohibary", PARENT="Vakinankaratra")])
        call_command("importer_bd100", regions, niveau="REGION", stdout=StringIO())
        call_command("importer_bd100", communes, niveau="COMMUNE", stdout=StringIO())
        # La commune cherche un district ; il n'y en a pas, elle reste orpheline.
        commune = Zone.objects.get(niveau=NiveauAdministratif.COMMUNE)
        self.assertIsNone(commune.parent)

    def test_le_rattachement_suit_la_colonne_parent(self):
        districts = ecrire_geojson([boite(-19.0, 47.0, 0.5, NOM="Betafo",
                                          PARENT="Vakinankaratra")])
        regions = ecrire_geojson([boite(-19.0, 47.0, 1.0, NOM="Vakinankaratra")])
        call_command("importer_bd100", regions, niveau="REGION", stdout=StringIO())
        call_command("importer_bd100", districts, niveau="DISTRICT", stdout=StringIO())
        district = Zone.objects.get(niveau=NiveauAdministratif.DISTRICT)
        self.assertEqual(district.parent.nom, "Vakinankaratra")
        self.assertEqual(district.chemin, "Betafo · Vakinankaratra")

    def test_les_noms_se_rapprochent_malgre_la_casse(self):
        regions = ecrire_geojson([boite(-19.0, 47.0, 1.0, NOM="Vakinankaratra")])
        districts = ecrire_geojson([boite(-19.0, 47.0, 0.5, NOM="Betafo",
                                          PARENT="VAKINANKARATRA")])
        call_command("importer_bd100", regions, niveau="REGION", stdout=StringIO())
        call_command("importer_bd100", districts, niveau="DISTRICT", stdout=StringIO())
        self.assertIsNotNone(Zone.objects.get(nom="Betafo").parent)

    def test_l_essai_n_enregistre_rien(self):
        chemin = ecrire_geojson([boite(-19.0, 47.0, 1.0, NOM="Vakinankaratra")])
        call_command("importer_bd100", chemin, niveau="REGION", essai=True,
                     stdout=StringIO())
        self.assertEqual(Zone.objects.count(), 0)

    def test_un_fichier_vide_est_refuse(self):
        chemin = ecrire_geojson([])
        with self.assertRaises(CommandError):
            call_command("importer_bd100", chemin, niveau="REGION",
                         stdout=StringIO())

    def test_relancer_l_import_met_a_jour_sans_doubler(self):
        chemin = ecrire_geojson([boite(-19.0, 47.0, 1.0, NOM="Vakinankaratra",
                                       CODE="REG-001")])
        for _ in range(2):
            call_command("importer_bd100", chemin, niveau="REGION", stdout=StringIO())
        self.assertEqual(Zone.objects.filter(niveau="REGION").count(), 1)

    def test_le_contour_simplifie_est_stocke_a_part(self):
        """L'original sert aux calculs, l'allégé à l'affichage."""
        dense = [[47 + 0.0005 * pas, -19] for pas in range(100)]
        dense += [[47.05, -18.95], [47, -18.95], [47, -19]]
        entite = {"type": "Feature", "properties": {"NOM": "Dense"},
                  "geometry": {"type": "Polygon", "coordinates": [dense]}}
        call_command("importer_bd100", ecrire_geojson([entite]), niveau="REGION",
                     stdout=StringIO())
        zone = Zone.objects.get(nom="Dense")
        self.assertGreater(len(zone.contour[0]), len(zone.contour_simplifie[0]))


class ParcelleEtDecoupage(APITestCase):
    """Le découpage commande les libellés, et contrôle la position."""

    def setUp(self):
        self.region = Zone.objects.create(
            code="REG-1", nom="Vakinankaratra", niveau=NiveauAdministratif.REGION)
        self.district = Zone.objects.create(
            code="DIS-1", nom="Betafo", niveau=NiveauAdministratif.DISTRICT,
            parent=self.region)
        self.commune = Zone.objects.create(
            code="COM-1", nom="Ambohibary", niveau=NiveauAdministratif.COMMUNE,
            parent=self.district,
            contour=[[[-19.1, 46.9], [-19.1, 47.1], [-18.9, 47.1], [-18.9, 46.9]]])
        self.curateur = Utilisateur.objects.create_user(
            "cur", password="motdepasse-long", role=Role.CURATEUR)

    def test_la_zone_remplit_les_libelles(self):
        """Les quatre champs texte sont recopiés : un export édité dans deux
        ans doit porter le nom tel qu'il était à la saisie."""
        parcelle = Parcelle.objects.create(
            code="P-1", nom="Essai", surface_ha=Decimal("1"), zone=self.commune)
        self.assertEqual(parcelle.region, "Vakinankaratra")
        self.assertEqual(parcelle.district, "Betafo")
        self.assertEqual(parcelle.commune, "Ambohibary")
        self.assertEqual(parcelle.fokontany, "")

    def test_une_position_dans_la_zone_est_coherente(self):
        parcelle = Parcelle.objects.create(
            code="P-2", nom="Dedans", surface_ha=Decimal("1"), zone=self.commune,
            latitude=Decimal("-19.00000"), longitude=Decimal("47.00000"))
        self.assertTrue(parcelle.coherente_avec_zone)

    def test_une_position_hors_de_la_zone_est_signalee(self):
        """La faute de saisie visée : des coordonnées en bord de mer sur une
        parcelle déclarée sur les hauts plateaux."""
        parcelle = Parcelle.objects.create(
            code="P-3", nom="Ailleurs", surface_ha=Decimal("1"), zone=self.commune,
            latitude=Decimal("-18.14900"), longitude=Decimal("49.40200"))
        self.assertFalse(parcelle.coherente_avec_zone)
        from apps.semences import alertes
        types = [a["type"] for a in alertes.toutes()["alertes"]]
        self.assertIn("HORS_ZONE_DECLAREE", types)

    def test_sans_contour_la_question_ne_se_pose_pas(self):
        """Une zone importée sans géométrie ne doit accuser personne."""
        sans_contour = Zone.objects.create(
            code="COM-2", nom="Sans limites", niveau=NiveauAdministratif.COMMUNE)
        parcelle = Parcelle.objects.create(
            code="P-4", nom="Essai", surface_ha=Decimal("1"), zone=sans_contour,
            latitude=Decimal("-19.00000"), longitude=Decimal("47.00000"))
        self.assertIsNone(parcelle.coherente_avec_zone)

    def test_une_region_est_refusee_comme_zone_de_parcelle(self):
        self.client.force_authenticate(self.curateur)
        reponse = self.client.post("/api/parcelles/", {
            "code": "P-5", "nom": "Trop large", "surface_ha": "1",
            "zone": self.region.pk}, format="json")
        self.assertEqual(reponse.status_code, 400)
        self.assertIn("zone", reponse.data)

    def test_le_decoupage_se_consulte_par_niveau(self):
        self.client.force_authenticate(self.curateur)
        reponse = self.client.get("/api/zones/?niveau=COMMUNE")
        self.assertEqual(reponse.data["count"], 1)
        enfants = self.client.get(f"/api/zones/?parent={self.district.pk}")
        self.assertEqual(enfants.data["count"], 1)

    def test_la_carte_sert_les_contours_alleges(self):
        self.client.force_authenticate(self.curateur)
        reponse = self.client.get("/api/zones/carte/?niveau=COMMUNE")
        self.assertEqual(len(reponse.data["zones"]), 1)
        self.assertEqual(reponse.data["zones"][0]["nom"], "Ambohibary")

    def test_le_decoupage_ne_se_modifie_pas_par_l_api(self):
        """Il vient d'un jeu officiel : on le recharge, on ne le corrige pas."""
        self.client.force_authenticate(self.curateur)
        reponse = self.client.patch(f"/api/zones/{self.commune.pk}/",
                                    {"nom": "Autre"}, format="json")
        # 403 : les droits par rôle refusent avant que la vue en lecture seule
        # ait l'occasion de répondre 405. Le refus compte, pas son code.
        self.assertIn(reponse.status_code, (403, 405))
        self.commune.refresh_from_db()
        self.assertEqual(self.commune.nom, "Ambohibary")
