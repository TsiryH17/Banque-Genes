"""Tests de l'import Excel, exécutés sur le vrai gabarit de collecte."""
import shutil
import tempfile
from pathlib import Path

from django.conf import settings
from django.test import TestCase
from openpyxl import load_workbook

from apps.conservation.models import Accession, Lot
from apps.imports.services import (PREMIERE_LIGNE_DONNEES, importer_accessions,
                                   importer_stocks)

GABARIT = settings.BASE_DIR / "docs" / "Gabarit_Collecte_BanqueGenes_FOFIFA.xlsx"

ACCESSIONS = [
    # domaine, numéro, site, genre, espèce, culture, nom, lat, lon, alt
    ["Végétal (cultures)", "RIZ-90001", "Dép. Recherches Rizicoles", "Oryza", "sativa",
     "Riz", "Vary lava mena", -19.86541, 47.03322, 1520],
    ["Végétal (cultures)", "RIZ-90002", "Dép. Recherches Rizicoles", "Oryza", "sativa",
     "Riz", "Vary malady", -17.83120, 48.41050, 780],
    # Ligne fautive : latitude hors limites.
    ["Végétal (cultures)", "RIZ-90003", "Dép. Recherches Rizicoles", "Oryza", "sativa",
     "Riz", "Variété fautive", 999, 47.0, 900],
    # Ligne fautive : numéro d'accession absent.
    ["Végétal (cultures)", "", "Dép. Recherches Rizicoles", "Oryza", "sativa",
     "Riz", "Sans numéro", -19.0, 47.0, 900],
]


def remplir_gabarit(destination):
    """Recopie le gabarit envoyé aux départements et y écrit un jeu d'essai."""
    shutil.copy(GABARIT, destination)
    classeur = load_workbook(destination)

    feuille = classeur["Accessions"]
    for decalage, donnees in enumerate(ACCESSIONS):
        ligne = PREMIERE_LIGNE_DONNEES + decalage
        for colonne, valeur in enumerate(donnees, start=1):
            if colonne <= 7:
                feuille.cell(row=ligne, column=colonne, value=valeur)
        feuille.cell(row=ligne, column=8, value=donnees[6])        # nom de la variété
        feuille.cell(row=ligne, column=9, value="Variété ou race locale")
        feuille.cell(row=ligne, column=12, value=donnees[7])       # latitude
        feuille.cell(row=ligne, column=13, value=donnees[8])       # longitude
        feuille.cell(row=ligne, column=14, value=donnees[9])       # altitude
        feuille.cell(row=ligne, column=20, value="Oui")            # distribution
        feuille.cell(row=ligne, column=21, value="Oui")            # catalogue

    stocks = classeur["Stocks"]
    lignes_stocks = [
        ("RIZ-90001", "L-2019-01", "Dép. Recherches Rizicoles", "CF1 · B · boîte 12",
         850, "g", 87, "Conservation"),
        ("RIZ-90002", "C-2025-01", "Station d'Antsirabe", "Magasin semences",
         180, "kg", 88, "Commercial"),
        # Accession inconnue : la ligne doit être rejetée, pas créée au passage.
        ("RIZ-99999", "L-2019-99", "Dép. Recherches Rizicoles", "CF1 · B · boîte 99",
         100, "g", 90, "Conservation"),
        # Unité non reconnue.
        ("RIZ-90001", "L-2019-02", "Dép. Recherches Rizicoles", "CF1 · B · boîte 13",
         50, "sachets", 90, "Conservation"),
    ]
    for decalage, donnees in enumerate(lignes_stocks):
        ligne = PREMIERE_LIGNE_DONNEES + decalage
        numero, code, site, emplacement, quantite, unite, taux, usage = donnees
        stocks.cell(row=ligne, column=1, value=numero)
        stocks.cell(row=ligne, column=2, value=code)
        stocks.cell(row=ligne, column=3, value=site)
        stocks.cell(row=ligne, column=4, value=emplacement)
        stocks.cell(row=ligne, column=6, value=quantite)
        stocks.cell(row=ligne, column=7, value=unite)
        stocks.cell(row=ligne, column=10, value=taux)
        stocks.cell(row=ligne, column=11, value=usage)

    classeur.save(destination)
    return destination


class ImportDuGabarit(TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.dossier = tempfile.mkdtemp()
        cls.fichier = remplir_gabarit(Path(cls.dossier) / "collecte.xlsx")

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.dossier, ignore_errors=True)
        super().tearDownClass()

    def test_le_gabarit_de_reference_est_livre_avec_le_projet(self):
        self.assertTrue(GABARIT.exists(), "Le gabarit de collecte doit rester dans docs/.")

    def test_les_lignes_valides_sont_creees(self):
        rapport = importer_accessions(self.fichier)
        self.assertEqual(rapport.crees, 2)
        self.assertTrue(Accession.objects.filter(numero="RIZ-90001").exists())

    def test_les_lignes_fautives_sont_rejetees_avec_leur_motif(self):
        rapport = importer_accessions(self.fichier)
        self.assertEqual(len(rapport.rejets), 2)
        motifs = " ".join(" ".join(rejet["erreurs"]) for rejet in rapport.rejets)
        self.assertIn("Latitude hors limites", motifs)
        self.assertIn("numéro d'accession est obligatoire", motifs)

    def test_la_ligne_d_exemple_du_gabarit_n_est_pas_importee(self):
        """La ligne 5 est un exemple fictif : la lecture commence en ligne 6."""
        importer_accessions(self.fichier)
        self.assertFalse(Accession.objects.filter(numero="EX-0001").exists())

    def test_la_simulation_n_enregistre_rien(self):
        rapport = importer_accessions(self.fichier, simulation=True)
        self.assertEqual(rapport.crees, 2)
        self.assertEqual(Accession.objects.count(), 0)

    def test_un_second_import_met_a_jour_sans_dupliquer(self):
        importer_accessions(self.fichier)
        rapport = importer_accessions(self.fichier)
        self.assertEqual(rapport.crees, 0)
        self.assertEqual(rapport.mis_a_jour, 2)
        self.assertEqual(Accession.objects.count(), 2)

    def test_les_stocks_suivent_les_accessions(self):
        importer_accessions(self.fichier)
        rapport = importer_stocks(self.fichier)
        self.assertEqual(rapport.crees, 2)
        self.assertEqual(len(rapport.rejets), 2)
        motifs = " ".join(" ".join(rejet["erreurs"]) for rejet in rapport.rejets)
        self.assertIn("Aucune accession", motifs)
        self.assertIn("Unité", motifs)

    def test_l_usage_du_lot_decide_de_la_vente(self):
        importer_accessions(self.fichier)
        importer_stocks(self.fichier)
        conservation = Lot.objects.get(code="L-2019-01")
        commercial = Lot.objects.get(code="C-2025-01")
        self.assertFalse(conservation.vendable)
        self.assertTrue(commercial.vendable)

    def test_un_fichier_sans_le_bon_onglet_est_refuse(self):
        from openpyxl import Workbook
        autre = Path(self.dossier) / "autre.xlsx"
        classeur = Workbook()
        classeur.active.title = "Feuille1"
        classeur.save(autre)
        with self.assertRaises(ValueError):
            importer_accessions(autre)


class PerimetreApresImport(TestCase):
    """Un curateur doit voir ce qu'il vient d'importer, sans voir plus."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.dossier = tempfile.mkdtemp()
        cls.fichier = remplir_gabarit(Path(cls.dossier) / "collecte.xlsx")

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.dossier, ignore_errors=True)
        super().tearDownClass()

    def setUp(self):
        from apps.core.models import Role, Utilisateur
        from apps.referentiels.models import Site

        self.site_connu = Site.objects.create(code="CONNU", nom="Station connue")
        self.curateur = Utilisateur.objects.create_user(
            "curateur", password="motdepasse-long-2026", role=Role.CURATEUR)
        self.curateur.sites.add(self.site_connu)

    def visibles(self):
        """Reproduit le filtrage appliqué par l'API au curateur."""
        from apps.conservation.models import Accession
        sites = list(self.curateur.sites.values_list("pk", flat=True))
        return Accession.objects.filter(site_detenteur__in=sites).count()

    def test_le_site_cree_a_l_import_entre_dans_le_perimetre(self):
        rapport = importer_accessions(self.fichier, utilisateur=self.curateur)
        self.assertEqual(rapport.crees, 2)
        self.assertIn("Dép. Recherches Rizicoles", rapport.sites_crees)
        self.assertEqual(rapport.hors_perimetre, 0,
                         "les lignes du site créé ne sont pas hors périmètre")
        self.assertEqual(self.visibles(), 2, "le curateur doit voir ce qu'il a importé")

    def test_la_simulation_ne_touche_pas_au_perimetre(self):
        importer_accessions(self.fichier, utilisateur=self.curateur, simulation=True)
        self.assertEqual(list(self.curateur.sites.values_list("nom", flat=True)),
                         ["Station connue"])

    def test_un_site_existant_hors_perimetre_est_signale_sans_etre_ouvert(self):
        from apps.referentiels.models import Site

        Site.objects.create(code="AUTRE", nom="Dép. Recherches Rizicoles")
        rapport = importer_accessions(self.fichier, utilisateur=self.curateur)
        self.assertEqual(rapport.hors_perimetre, 2)
        self.assertEqual(rapport.sites_crees, [])
        self.assertEqual(self.visibles(), 0)
        self.assertEqual(self.curateur.sites.count(), 1)
