"""Tests des règles de gestion énoncées dans le cahier des charges."""
import datetime
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.test import TestCase
from rest_framework.test import APITestCase

from apps.conservation.models import Accession, Lot, Mouvement, TestViabilite
from apps.core.models import Domaine, Role, Utilisateur
from apps.referentiels.models import Emplacement, Site, Taxon, TypeConservation


def jeu_minimal():
    site = Site.objects.create(code="TEST", nom="Station de test")
    emplacement = Emplacement.objects.create(site=site, code="CF1-A",
                                             type_conservation=TypeConservation.CHAMBRE_FROIDE)
    taxon = Taxon.objects.create(genre="Oryza", espece="sativa", nom_commun="Riz",
                                 culture="Riz", seuil_germination=75)
    accession = Accession.objects.create(numero="RIZ-00001", taxon=taxon,
                                         site_detenteur=site, domaine=Domaine.VEGETAL)
    return site, emplacement, taxon, accession


class RegleNumeroAccession(TestCase):
    def setUp(self):
        self.site, self.emplacement, self.taxon, self.accession = jeu_minimal()

    def test_le_numero_ne_se_supprime_jamais(self):
        """Un numéro d'accession n'est jamais réutilisé : la suppression est refusée."""
        with self.assertRaises(ValidationError):
            self.accession.delete()
        self.assertTrue(Accession.objects.filter(numero="RIZ-00001").exists())

    def test_une_accession_perdue_passe_en_historique(self):
        self.accession.statut = Accession.Statut.HISTORIQUE
        self.accession.save()
        self.assertEqual(Accession.objects.get(pk=self.accession.pk).statut, "HISTORIQUE")


class RegleViabilite(TestCase):
    def setUp(self):
        self.site, self.emplacement, self.taxon, self.accession = jeu_minimal()
        self.lot = Lot.objects.create(accession=self.accession, code="L-01",
                                      emplacement=self.emplacement, quantite=Decimal("500"),
                                      unite=Lot.Unite.G)

    def test_le_test_met_a_jour_le_lot(self):
        TestViabilite.objects.create(lot=self.lot, date=datetime.date(2026, 3, 10),
                                     taux_germination=68)
        self.lot.refresh_from_db()
        self.assertEqual(self.lot.dernier_taux, 68)
        self.assertEqual(self.lot.date_dernier_test, datetime.date(2026, 3, 10))

    def test_un_lot_sous_le_seuil_est_bloque(self):
        TestViabilite.objects.create(lot=self.lot, taux_germination=68)
        self.lot.refresh_from_db()
        self.assertTrue(self.lot.sous_seuil_viabilite)
        self.assertTrue(self.lot.bloque)

    def test_un_lot_au_dessus_du_seuil_reste_disponible(self):
        TestViabilite.objects.create(lot=self.lot, taux_germination=88)
        self.lot.refresh_from_db()
        self.assertFalse(self.lot.bloque)

    def test_le_seuil_du_taxon_prime_sur_le_seuil_general(self):
        self.taxon.seuil_germination = 60
        self.taxon.save()
        TestViabilite.objects.create(lot=self.lot, taux_germination=68)
        self.lot.refresh_from_db()
        self.assertFalse(self.lot.bloque)

    def test_le_prochain_test_est_calcule(self):
        TestViabilite.objects.create(lot=self.lot, date=datetime.date(2026, 3, 10),
                                     taux_germination=88)
        self.lot.refresh_from_db()
        self.assertEqual(self.lot.prochain_test_du, datetime.date(2029, 3, 10))


class RegleSortieDeMateriel(TestCase):
    def setUp(self):
        self.site, self.emplacement, self.taxon, self.accession = jeu_minimal()
        self.lot = Lot.objects.create(accession=self.accession, code="L-01",
                                      emplacement=self.emplacement, quantite=Decimal("500"),
                                      unite=Lot.Unite.G, dernier_taux=90)

    def test_une_sortie_decremente_et_trace(self):
        self.lot.sortir(100, motif="Demande de recherche")
        self.lot.refresh_from_db()
        self.assertEqual(self.lot.quantite, Decimal("400"))
        mouvement = Mouvement.objects.get(lot=self.lot)
        self.assertEqual(mouvement.type, Mouvement.Type.SORTIE)
        self.assertEqual(mouvement.quantite, Decimal("100"))

    def test_une_sortie_superieure_au_stock_est_refusee(self):
        with self.assertRaises(ValidationError):
            self.lot.sortir(900, motif="Trop")
        self.lot.refresh_from_db()
        self.assertEqual(self.lot.quantite, Decimal("500"))

    def test_un_lot_bloque_ne_sort_pas(self):
        self.lot.dernier_taux = 60
        self.lot.save()
        with self.assertRaises(ValidationError):
            self.lot.sortir(10, motif="Lot bloqué")

    def test_une_quantite_negative_est_refusee(self):
        with self.assertRaises(ValidationError):
            self.lot.sortir(-5, motif="Négatif")


class RegleStockCommercial(TestCase):
    def setUp(self):
        self.site, self.emplacement, self.taxon, self.accession = jeu_minimal()

    def test_seul_le_lot_commercial_est_vendable(self):
        """Le stock de conservation n'alimente jamais la boutique."""
        conservation = Lot.objects.create(accession=self.accession, code="L-01",
                                          emplacement=self.emplacement, quantite=500,
                                          usage=Lot.Usage.CONSERVATION)
        commercial = Lot.objects.create(accession=self.accession, code="C-01",
                                        emplacement=self.emplacement, quantite=180,
                                        unite=Lot.Unite.KG, usage=Lot.Usage.COMMERCIAL)
        self.assertFalse(conservation.vendable)
        self.assertTrue(commercial.vendable)

    def test_quantite_critique_sur_les_unites_comptees(self):
        lot = Lot.objects.create(accession=self.accession, code="V-01",
                                 emplacement=self.emplacement, quantite=3,
                                 unite=Lot.Unite.PLANTS)
        self.assertTrue(lot.quantite_critique)
        self.assertTrue(lot.bloque)


class ExportMcpd(TestCase):
    def test_les_champs_mcpd_sont_renseignes(self):
        site, emplacement, taxon, accession = jeu_minimal()
        accession.nom_accession = "Vary lava mena"
        accession.date_acquisition = datetime.date(2012, 4, 18)
        accession.save()
        donnees = accession.donnees_mcpd()
        self.assertEqual(donnees["ACCENUMB"], "RIZ-00001")
        self.assertEqual(donnees["GENUS"], "Oryza")
        self.assertEqual(donnees["ACQDATE"], "20120418")
        self.assertEqual(donnees["INSTCODE"], "TEST")


class DroitsParRoleApi(APITestCase):
    def setUp(self):
        self.site, self.emplacement, self.taxon, self.accession = jeu_minimal()
        self.curateur = Utilisateur.objects.create_user(
            "curateur", password="motdepasse-long-2026", role=Role.CURATEUR)
        self.technicien = Utilisateur.objects.create_user(
            "technicien", password="motdepasse-long-2026", role=Role.TECHNICIEN)
        self.lot = Lot.objects.create(accession=self.accession, code="L-01",
                                      emplacement=self.emplacement, quantite=500,
                                      dernier_taux=90)

    def donnees_accession(self, numero):
        return {"numero": numero, "taxon": self.taxon.pk,
                "site_detenteur": self.site.pk, "domaine": Domaine.VEGETAL}

    def test_le_curateur_cree_une_accession(self):
        self.client.force_authenticate(self.curateur)
        reponse = self.client.post("/api/accessions/", self.donnees_accession("RIZ-00002"))
        self.assertEqual(reponse.status_code, 201)

    def test_le_technicien_ne_cree_pas_d_accession(self):
        self.client.force_authenticate(self.technicien)
        reponse = self.client.post("/api/accessions/", self.donnees_accession("RIZ-00003"))
        self.assertEqual(reponse.status_code, 403)

    def test_le_technicien_lit_les_accessions(self):
        self.client.force_authenticate(self.technicien)
        self.assertEqual(self.client.get("/api/accessions/").status_code, 200)

    def test_le_technicien_ne_sort_pas_de_materiel(self):
        """La sortie de matériel est réservée au curateur."""
        self.client.force_authenticate(self.technicien)
        reponse = self.client.post(f"/api/lots/{self.lot.pk}/sortir/",
                                   {"quantite": 10, "motif": "Essai"})
        self.assertEqual(reponse.status_code, 403)

    def test_le_curateur_sort_du_materiel(self):
        self.client.force_authenticate(self.curateur)
        reponse = self.client.post(
            f"/api/lots/{self.lot.pk}/sortir/",
            {"quantite": 10, "motif": "Demande de recherche",
             "destination": "Programme riz — station d'Ambatobe"})
        self.assertEqual(reponse.status_code, 201)
        self.lot.refresh_from_db()
        self.assertEqual(self.lot.quantite, Decimal("490"))
        # Le solde est recopié sur le mouvement : c'est ce qui permet de
        # repérer plus tard une quantité modifiée hors du journal.
        self.assertEqual(Decimal(reponse.data["solde_apres"]), Decimal("490"))
        self.assertTrue(reponse.data["justifie"])

    def test_une_sortie_sans_destinataire_est_refusee(self):
        """Le cœur du problème des sorties clandestines : une ligne sans
        destinataire ne permet, six mois plus tard, de retrouver personne."""
        self.client.force_authenticate(self.curateur)
        reponse = self.client.post(f"/api/lots/{self.lot.pk}/sortir/",
                                   {"quantite": 10, "motif": "Sortie"})
        self.assertEqual(reponse.status_code, 400)
        self.assertIn("destination", reponse.data)
        self.lot.refresh_from_db()
        self.assertEqual(self.lot.quantite, Decimal("500"))

    def test_la_suppression_d_une_accession_est_refusee(self):
        self.client.force_authenticate(self.curateur)
        reponse = self.client.delete(f"/api/accessions/{self.accession.pk}/")
        self.assertEqual(reponse.status_code, 409)

    def test_l_api_exige_une_authentification(self):
        self.assertEqual(self.client.get("/api/accessions/").status_code, 401)


class CataloguePublic(APITestCase):
    def setUp(self):
        self.site, self.emplacement, self.taxon, self.accession = jeu_minimal()
        self.accession.lieu_collecte = "Vakinankaratra, Antsirabe II"
        self.accession.visible_catalogue = True
        self.accession.save()

    def test_le_catalogue_est_ouvert_sans_compte(self):
        reponse = self.client.get("/api/catalogue/")
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(reponse.data["count"], 1)

    def test_le_lieu_de_collecte_n_est_jamais_publie(self):
        """Donnée confidentielle : elle ne doit pas sortir par l'API publique."""
        reponse = self.client.get("/api/catalogue/")
        fiche = reponse.data["results"][0]
        self.assertNotIn("lieu_collecte", fiche)
        self.assertNotIn("latitude", fiche)

    def test_une_accession_non_publiee_reste_invisible(self):
        self.accession.visible_catalogue = False
        self.accession.save()
        self.assertEqual(self.client.get("/api/catalogue/").data["count"], 0)


class EtiquetteImprimable(APITestCase):
    def setUp(self):
        self.site, self.emplacement, self.taxon, self.accession = jeu_minimal()
        self.accession.nom_accession = "Vary lava mena"
        self.accession.save()
        Lot.objects.create(accession=self.accession, code="L-01",
                           emplacement=self.emplacement, quantite=500)
        self.curateur = Utilisateur.objects.create_user(
            "curateur", password="motdepasse-long-2026", role=Role.CURATEUR)

    def test_l_etiquette_est_un_pdf(self):
        self.client.force_authenticate(self.curateur)
        reponse = self.client.get(f"/api/accessions/{self.accession.pk}/etiquette/")
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(reponse["Content-Type"], "application/pdf")
        self.assertTrue(reponse.content.startswith(b"%PDF"))

    def test_on_peut_demander_plusieurs_exemplaires(self):
        self.client.force_authenticate(self.curateur)
        une = self.client.get(f"/api/accessions/{self.accession.pk}/etiquette/")
        six = self.client.get(f"/api/accessions/{self.accession.pk}/etiquette/?copies=6")
        self.assertGreater(len(six.content), len(une.content))

    def test_l_etiquette_demande_une_session(self):
        self.assertEqual(
            self.client.get(f"/api/accessions/{self.accession.pk}/etiquette/").status_code, 401)
