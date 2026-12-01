"""Scan d'étiquette, statistiques annuelles, fiche variété et page de partage."""
from decimal import Decimal

from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APITestCase

from apps.conservation.models import Accession, Lot
from apps.conservation.statistiques import statistiques
from apps.conservation.tests import jeu_minimal
from apps.core.models import Domaine, Role, Utilisateur
from apps.referentiels.models import Emplacement, Site, TypeConservation
from apps.ventes.models import Produit


class ScanEtiquette(APITestCase):
    def setUp(self):
        self.site, self.emplacement, self.taxon, self.accession = jeu_minimal()
        self.lot = Lot.objects.create(accession=self.accession, code="L-2026-01",
                                      emplacement=self.emplacement, quantite=Decimal("100"),
                                      unite=Lot.Unite.GRAINES)
        self.curateur = Utilisateur.objects.create_user(
            username="curateur", password="motdepasse-long-2026", role=Role.CURATEUR)
        self.client.force_authenticate(self.curateur)

    def test_un_numero_d_accession_ouvre_l_accession(self):
        reponse = self.client.get("/api/recherche-code/", {"code": "RIZ-00001"})
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(reponse.data["type"], "accession")
        self.assertEqual(reponse.data["id"], self.accession.pk)

    def test_un_code_de_lot_renvoie_vers_son_accession(self):
        reponse = self.client.get("/api/recherche-code/", {"code": "L-2026-01"})
        self.assertEqual(reponse.data["type"], "lot")
        self.assertEqual(reponse.data["accession_id"], self.accession.pk)

    def test_la_casse_est_ignoree(self):
        """Une étiquette givrée se relit mal : on n'ajoute pas la casse aux ennuis."""
        self.assertEqual(self.client.get("/api/recherche-code/",
                                         {"code": "riz-00001"}).status_code, 200)

    def test_un_code_inconnu_repond_404_avec_une_explication(self):
        reponse = self.client.get("/api/recherche-code/", {"code": "INEXISTANT"})
        self.assertEqual(reponse.status_code, 404)
        self.assertIn("autre site", reponse.data["detail"])

    def test_scanner_ne_contourne_pas_le_perimetre(self):
        """Scanner ne doit pas ouvrir une porte que les écrans tiennent fermée."""
        ailleurs = Site.objects.create(code="AUTRE", nom="Station d'ailleurs")
        Accession.objects.create(numero="MAIS-00001", taxon=self.taxon,
                                 site_detenteur=ailleurs, domaine=Domaine.VEGETAL)
        self.curateur.sites.add(self.site)
        reponse = self.client.get("/api/recherche-code/", {"code": "MAIS-00001"})
        self.assertEqual(reponse.status_code, 404)


class StatistiquesAnnuelles(APITestCase):
    def setUp(self):
        self.site, self.emplacement, self.taxon, self.accession = jeu_minimal()
        Lot.objects.create(accession=self.accession, code="L-01",
                           emplacement=self.emplacement, quantite=Decimal("100"),
                           unite=Lot.Unite.GRAINES, dernier_taux=40,
                           date_dernier_test=timezone.localdate())
        self.direction = Utilisateur.objects.create_user(
            username="direction", password="motdepasse-long-2026", role=Role.DIRECTION)
        self.client.force_authenticate(self.direction)

    def test_les_chiffres_de_l_annee_en_cours(self):
        reponse = self.client.get("/api/statistiques/")
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(reponse.data["annee"], timezone.localdate().year)
        self.assertEqual(reponse.data["conservation"]["accessions_actives"], 1)
        self.assertEqual(reponse.data["conservation"]["lots_bloques"], 1)

    def test_une_annee_sans_activite_ne_plante_pas(self):
        reponse = self.client.get("/api/statistiques/", {"annee": 1999})
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(reponse.data["conservation"]["accessions_nouvelles"], 0)
        self.assertEqual(reponse.data["ventes"]["chiffre_affaires"], 0)

    def test_l_export_csv_descend_un_tableau(self):
        reponse = self.client.get("/api/statistiques/", {"csv": "1"})
        self.assertEqual(reponse.status_code, 200)
        self.assertIn("text/csv", reponse["Content-Type"])
        self.assertIn("attachment", reponse["Content-Disposition"])
        self.assertIn("Conservation", reponse.content.decode("utf-8-sig"))

    def test_le_csv_ne_porte_qu_un_seul_marqueur_d_encodage(self):
        """Un BOM par ligne et Excel affiche des caractères parasites partout."""
        contenu = self.client.get("/api/statistiques/", {"csv": "1"}).content
        self.assertTrue(contenu.startswith(b"\xef\xbb\xbf"))
        self.assertEqual(contenu.count(b"\xef\xbb\xbf"), 1)

    def test_le_curateur_ne_voit_que_son_perimetre(self):
        ailleurs = Site.objects.create(code="AUTRE", nom="Station d'ailleurs")
        Accession.objects.create(numero="MAIS-00001", taxon=self.taxon,
                                 site_detenteur=ailleurs, domaine=Domaine.VEGETAL)
        curateur = Utilisateur.objects.create_user(
            username="curateur", password="motdepasse-long-2026", role=Role.CURATEUR)
        curateur.sites.add(self.site)
        chiffres = statistiques(utilisateur=curateur)
        self.assertEqual(chiffres["conservation"]["accessions_actives"], 1)


class MesAlertesAPI(APITestCase):
    def setUp(self):
        self.site, self.emplacement, self.taxon, self.accession = jeu_minimal()
        Lot.objects.create(accession=self.accession, code="L-FAIBLE",
                           emplacement=self.emplacement, quantite=Decimal("100"),
                           unite=Lot.Unite.GRAINES, dernier_taux=40,
                           date_dernier_test=timezone.localdate())
        curateur = Utilisateur.objects.create_user(
            username="curateur", password="motdepasse-long-2026", role=Role.CURATEUR)
        self.client.force_authenticate(curateur)

    def test_l_ecran_et_le_courriel_disent_la_meme_chose(self):
        reponse = self.client.get("/api/mes-alertes/")
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(reponse.data["total"], 1)
        self.assertEqual(reponse.data["lots_bloques"][0]["code"], "L-FAIBLE")


class FicheVariete(TestCase):
    def setUp(self):
        self.site, self.emplacement, self.taxon, self.accession = jeu_minimal()
        self.lot = Lot.objects.create(accession=self.accession, code="L-COM",
                                      emplacement=self.emplacement, quantite=Decimal("100"),
                                      unite=Lot.Unite.KG, usage=Lot.Usage.COMMERCIAL)
        self.produit = Produit.objects.create(
            nom="Semence de riz — essai", domaine=Domaine.VEGETAL,
            accession=self.accession, lot=self.lot, conditionnement="sac de 5 kg",
            quantite_par_unite=Decimal("5"), prix=Decimal("4500"), publie=True)

    def test_une_accession_sans_rubrique_n_a_pas_de_fiche(self):
        self.assertFalse(self.accession.fiche_renseignee)

    def test_une_seule_rubrique_suffit_a_ouvrir_la_fiche(self):
        self.accession.cycle_jours = 120
        self.accession.save()
        self.assertTrue(self.accession.fiche_renseignee)

    def test_la_boutique_publie_la_fiche_quand_elle_existe(self):
        self.accession.rendement = "3 t/ha"
        self.accession.save()
        reponse = self.client.get("/api/boutique/")
        produit = reponse.json()["results"][0]
        self.assertEqual(produit["variete"]["rendement"], "3 t/ha")

    def test_pas_de_rubrique_vide_dans_la_boutique(self):
        reponse = self.client.get("/api/boutique/")
        self.assertIsNone(reponse.json()["results"][0]["variete"])

    def test_la_page_de_partage_porte_les_balises_open_graph(self):
        """WhatsApp et Facebook n'exécutent pas React : la page doit être servie
        par Django, balises comprises."""
        reponse = self.client.get(f"/partage/produit/{self.produit.pk}/")
        self.assertEqual(reponse.status_code, 200)
        corps = reponse.content.decode()
        self.assertIn('property="og:title"', corps)
        self.assertIn("Semence de riz", corps)
        self.assertIn(f"/boutique?produit={self.produit.pk}", corps)

    def test_un_produit_non_publie_ne_se_partage_pas(self):
        self.produit.publie = False
        self.produit.save()
        self.assertEqual(
            self.client.get(f"/partage/produit/{self.produit.pk}/").status_code, 404)
