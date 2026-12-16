"""Lecture du BD100 déjà projeté, au format de FOFIPATRIM."""
import gzip
import json
import tempfile
from pathlib import Path

from django.core.management import CommandError, call_command
from django.test import TestCase

from apps.referentiels import bd100_projete
from apps.referentiels.models import NiveauAdministratif, Zone
from apps.semences.models import Parcelle


def chemin_rectangle(x0, y0, x1, y1):
    """Chemin SVG d'un rectangle, comme en écrit FOFIPATRIM."""
    return (f"M{x0} {y0}L{x1} {y0}L{x1} {y1}L{x0} {y1}L{x0} {y0}")


def projeter(latitude, longitude):
    """Degrés -> repère de la carte : l'aller de bd100_projete.vers_degres."""
    return (bd100_projete.X_PAR_LON * longitude + bd100_projete.X_ORIGINE,
            bd100_projete.Y_PAR_LAT * latitude + bd100_projete.Y_ORIGINE)


def fichier_minimal(dossier, compresse=True):
    """Un découpage d'essai : une région, un district, deux communes,
    deux fokontany dont les codes se répètent d'une commune à l'autre."""
    x0, y0 = projeter(-19.0, 47.0)
    x1, y1 = projeter(-20.0, 48.0)
    xm, ym = projeter(-19.5, 47.5)
    grand = chemin_rectangle(x0, y0, x1, y1)
    haut = chemin_rectangle(x0, y0, x1, ym)
    bas = chemin_rectangle(x0, ym, x1, y1)
    donnees = {
        "meta": {"source": "BD 100 FTM 2021 (essai)"},
        "niveaux": {
            "REGION": [{"code": "90", "nom": "Essai", "parent": None,
                        "d": grand, "lat": -19.5, "lon": 47.5}],
            "DISTRICT": [{"code": "901", "nom": "Essai Centre", "parent": "90",
                          "d": grand, "lat": -19.5, "lon": 47.5}],
            "COMMUNE": [
                {"code": "901001", "nom": "Haut", "parent": "901",
                 "d": haut, "lat": -19.25, "lon": 47.5},
                {"code": "901002", "nom": "Bas", "parent": "901",
                 "d": bas, "lat": -19.75, "lon": 47.5},
            ],
            "FOKONTANY": [
                {"code": "001", "nom": "Haut Nord", "parent": "901001",
                 "d": haut, "lat": -19.25, "lon": 47.5},
                {"code": "001", "nom": "Bas Sud", "parent": "901002",
                 "d": bas, "lat": -19.75, "lon": 47.5},
            ],
        },
    }
    nom = "bd100.json.gz" if compresse else "bd100.json"
    chemin = Path(dossier) / nom
    ouvrir = gzip.open if compresse else open
    with ouvrir(chemin, "wt", encoding="utf-8") as f:
        json.dump(donnees, f)
    return chemin


class ProjectionTest(TestCase):
    """L'affinité de FOFIPATRIM s'inverse exactement."""

    def test_l_aller_retour_retrouve_le_point(self):
        for latitude, longitude in [(-19.0, 47.0), (-25.6, 45.2), (-12.3, 49.3)]:
            x, y = projeter(latitude, longitude)
            la, lo = bd100_projete.vers_degres(x, y)
            self.assertAlmostEqual(la, latitude, places=9)
            self.assertAlmostEqual(lo, longitude, places=9)

    def test_un_chemin_a_plusieurs_M_donne_plusieurs_anneaux(self):
        a = chemin_rectangle(10, 10, 20, 20)
        b = chemin_rectangle(30, 30, 40, 40)
        anneaux = bd100_projete.anneaux_depuis_chemin(a + b)
        self.assertEqual(len(anneaux), 2)

    def test_un_anneau_de_moins_de_trois_points_est_ecarte(self):
        self.assertEqual(bd100_projete.anneaux_depuis_chemin("M10 10L20 20"), [])

    def test_un_chemin_vide_ne_casse_pas(self):
        self.assertEqual(bd100_projete.anneaux_depuis_chemin(""), [])
        self.assertEqual(bd100_projete.anneaux_depuis_chemin(None), [])


class LectureTest(TestCase):
    """Le fichier est lu, compressé ou non, et ses défauts sont nommés."""

    def test_le_fichier_compresse_est_lu(self):
        with tempfile.TemporaryDirectory() as d:
            meta, niveaux = bd100_projete.lire(fichier_minimal(d))
        self.assertIn("essai", meta["source"].lower())
        self.assertEqual(len(niveaux["FOKONTANY"]), 2)

    def test_le_fichier_non_compresse_est_lu(self):
        with tempfile.TemporaryDirectory() as d:
            _, niveaux = bd100_projete.lire(fichier_minimal(d, compresse=False))
        self.assertEqual(len(niveaux["REGION"]), 1)

    def test_un_json_sans_niveaux_est_refuse_avec_une_piste(self):
        with tempfile.TemporaryDirectory() as d:
            chemin = Path(d) / "autre.json"
            chemin.write_text('{"type": "FeatureCollection"}', encoding="utf-8")
            with self.assertRaises(bd100_projete.FichierIllisible) as cm:
                bd100_projete.lire(chemin)
        self.assertIn("importer_bd100", str(cm.exception))

    def test_un_niveau_manquant_est_nomme(self):
        with tempfile.TemporaryDirectory() as d:
            chemin = Path(d) / "partiel.json"
            chemin.write_text(json.dumps(
                {"niveaux": {"REGION": [], "DISTRICT": [], "COMMUNE": []}}),
                encoding="utf-8")
            with self.assertRaises(bd100_projete.FichierIllisible) as cm:
                bd100_projete.lire(chemin)
        self.assertIn("FOKONTANY", str(cm.exception))

    def test_un_fichier_illisible_est_refuse(self):
        with tempfile.TemporaryDirectory() as d:
            chemin = Path(d) / "casse.json"
            chemin.write_text("{ceci n'est pas du json", encoding="utf-8")
            with self.assertRaises(bd100_projete.FichierIllisible):
                bd100_projete.lire(chemin)


class ImportTest(TestCase):
    """La commande enregistre la hiérarchie et désamorce les codes locaux."""

    def importer(self, **options):
        with tempfile.TemporaryDirectory() as d:
            call_command("importer_bd100_fofipatrim", str(fichier_minimal(d)),
                         verbosity=0, **options)

    def test_les_quatre_niveaux_sont_importes_en_une_commande(self):
        self.importer()
        self.assertEqual(Zone.objects.count(), 6)
        for niveau, attendu in [("REGION", 1), ("DISTRICT", 1),
                                ("COMMUNE", 2), ("FOKONTANY", 2)]:
            self.assertEqual(Zone.objects.filter(niveau=niveau).count(), attendu,
                             f"niveau {niveau}")

    def test_le_code_d_un_fokontany_est_compose_avec_sa_commune(self):
        # Dans le fichier les deux fokontany portent « 001 » : sans
        # composition, le second écraserait le premier ou ferait doublon.
        self.importer()
        codes = set(Zone.objects.filter(niveau="FOKONTANY")
                    .values_list("code", flat=True))
        self.assertEqual(codes, {"901001-001", "901002-001"})

    def test_la_hierarchie_est_rattachee(self):
        self.importer()
        fokontany = Zone.objects.get(nom="Haut Nord")
        self.assertEqual(fokontany.parent.nom, "Haut")
        self.assertEqual(fokontany.parent.parent.nom, "Essai Centre")
        self.assertEqual(fokontany.parent.parent.parent.nom, "Essai")
        self.assertIsNone(fokontany.parent.parent.parent.parent)

    def test_les_contours_reviennent_en_degres(self):
        self.importer()
        region = Zone.objects.get(niveau="REGION")
        lats = [p[0] for p in region.contour[0]]
        lons = [p[1] for p in region.contour[0]]
        self.assertAlmostEqual(min(lats), -20.0, places=3)
        self.assertAlmostEqual(max(lats), -19.0, places=3)
        self.assertAlmostEqual(min(lons), 47.0, places=3)
        self.assertAlmostEqual(max(lons), 48.0, places=3)

    def test_la_source_du_fichier_est_conservee(self):
        self.importer()
        self.assertTrue(Zone.objects.filter(source__contains="BD 100").exists())

    def test_une_source_peut_etre_imposee(self):
        self.importer(source="BD100 2024")
        self.assertEqual(Zone.objects.first().source, "BD100 2024")

    def test_l_essai_n_enregistre_rien(self):
        self.importer(essai=True)
        self.assertEqual(Zone.objects.count(), 0)

    def test_sans_fokontany_s_arrete_a_la_commune(self):
        self.importer(sans_fokontany=True)
        self.assertEqual(Zone.objects.filter(niveau="FOKONTANY").count(), 0)
        self.assertEqual(Zone.objects.filter(niveau="COMMUNE").count(), 2)

    def test_remplacer_vide_le_decoupage_existant(self):
        Zone.objects.create(code="ZZ", nom="Ancienne",
                            niveau=NiveauAdministratif.REGION)
        self.importer(remplacer=True)
        self.assertFalse(Zone.objects.filter(code="ZZ").exists())
        self.assertEqual(Zone.objects.count(), 6)

    def test_un_fichier_absent_est_signale_clairement(self):
        with self.assertRaises(CommandError) as cm:
            call_command("importer_bd100_fofipatrim", "/introuvable.json.gz",
                         verbosity=0)
        self.assertIn("introuvable", str(cm.exception).lower())


class ContenantTest(TestCase):
    """La recherche par coordonnées descend la hiérarchie."""

    def setUp(self):
        with tempfile.TemporaryDirectory() as d:
            call_command("importer_bd100_fofipatrim", str(fichier_minimal(d)),
                         verbosity=0)

    def test_le_point_rend_le_fokontany_le_plus_fin(self):
        zone = Zone.contenant(-19.2, 47.5)
        self.assertEqual(zone.nom, "Haut Nord")
        self.assertEqual(zone.niveau, NiveauAdministratif.FOKONTANY)

    def test_la_descente_s_arrete_au_niveau_demande(self):
        zone = Zone.contenant(-19.2, 47.5, niveau=NiveauAdministratif.COMMUNE)
        self.assertEqual(zone.nom, "Haut")

    def test_deux_points_de_part_et_d_autre_donnent_deux_communes(self):
        self.assertEqual(Zone.contenant(-19.2, 47.5).parent.nom, "Haut")
        self.assertEqual(Zone.contenant(-19.8, 47.5).parent.nom, "Bas")

    def test_un_point_hors_du_decoupage_ne_rend_rien(self):
        self.assertIsNone(Zone.contenant(-5.0, 10.0))

    def test_sans_coordonnees_rien_n_est_cherche(self):
        self.assertIsNone(Zone.contenant(None, 47.5))
        self.assertIsNone(Zone.contenant(-19.2, None))


class ParcelleRattacheeTest(TestCase):
    """Le rattachement d'une parcelle survit au remplacement du découpage."""

    def setUp(self):
        with tempfile.TemporaryDirectory() as d:
            call_command("importer_bd100_fofipatrim", str(fichier_minimal(d)),
                         verbosity=0)

    def test_les_libelles_restent_apres_suppression_de_la_zone(self):
        from decimal import Decimal
        parcelle = Parcelle.objects.create(
            code="P-900", nom="Essai", surface_ha=Decimal("1"),
            zone=Zone.objects.get(nom="Haut Nord"),
            latitude=Decimal("-19.20000"), longitude=Decimal("47.50000"))
        self.assertEqual(parcelle.commune, "Haut")
        Zone.objects.all().delete()
        parcelle.refresh_from_db()
        # Zone est en SET_NULL : le rattachement disparaît, la trace écrite
        # reste, et un export d'archive demeure lisible.
        self.assertIsNone(parcelle.zone)
        self.assertEqual(parcelle.commune, "Haut")
