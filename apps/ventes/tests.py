"""Tests de la boutique. La règle centrale : le stock de conservation ne se vend pas."""
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.test import TestCase
from rest_framework.test import APITestCase

from apps.conservation.models import Accession, Lot, Mouvement
from apps.core.models import Domaine, Role, Utilisateur
from apps.referentiels.models import Emplacement, Site, Taxon
from apps.ventes.models import Client, Commande, LigneCommande, Paiement, Produit


def jeu_boutique():
    site = Site.objects.create(code="ANT", nom="Station d'Antsirabe", point_de_retrait=True)
    emplacement = Emplacement.objects.create(site=site, code="MAG")
    taxon = Taxon.objects.create(genre="Oryza", espece="sativa", nom_commun="Riz",
                                 seuil_germination=75)
    accession = Accession.objects.create(numero="RIZ-00001", taxon=taxon,
                                         site_detenteur=site, domaine=Domaine.VEGETAL)
    conservation = Lot.objects.create(accession=accession, code="L-01",
                                      emplacement=emplacement, quantite=Decimal("500"),
                                      unite=Lot.Unite.G, usage=Lot.Usage.CONSERVATION,
                                      dernier_taux=90)
    commercial = Lot.objects.create(accession=accession, code="C-01",
                                    emplacement=emplacement, quantite=Decimal("180"),
                                    unite=Lot.Unite.KG, usage=Lot.Usage.COMMERCIAL,
                                    dernier_taux=88)
    return site, accession, conservation, commercial


def produit_riz(accession, lot, site, **options):
    valeurs = {"nom": "Riz irrigué", "accession": accession, "lot": lot,
               "conditionnement": "sac de 5 kg", "quantite_par_unite": Decimal("5"),
               "prix": Decimal("4500"), "site_retrait": site, "publie": True}
    valeurs.update(options)
    return Produit.objects.create(**valeurs)


class RegleStockCommercial(TestCase):
    def setUp(self):
        self.site, self.accession, self.conservation, self.commercial = jeu_boutique()

    def test_un_lot_de_conservation_ne_peut_pas_alimenter_la_boutique(self):
        with self.assertRaises(ValidationError):
            produit_riz(self.accession, self.conservation, self.site)

    def test_un_lot_commercial_alimente_la_boutique(self):
        produit = produit_riz(self.accession, self.commercial, self.site)
        self.assertTrue(produit.en_stock)

    def test_le_stock_est_converti_en_unites_de_vente(self):
        """180 kg en sacs de 5 kg font 36 sacs."""
        produit = produit_riz(self.accession, self.commercial, self.site)
        self.assertEqual(produit.stock_disponible, 36)

    def test_publier_sans_lot_est_refuse(self):
        produit = Produit(nom="Semence sans lot", conditionnement="sac",
                          prix=Decimal("1000"), publie=True)
        with self.assertRaises(ValidationError):
            produit.clean()

    def test_la_precommande_se_publie_sans_lot(self):
        produit = Produit(nom="Plants à venir", conditionnement="plateau de 40",
                          prix=Decimal("9000"), publie=True, precommande=True)
        produit.clean()
        self.assertTrue(produit.en_stock)

    def test_le_lot_doit_appartenir_a_l_accession_annoncee(self):
        autre = Accession.objects.create(numero="RIZ-00002", taxon=self.accession.taxon,
                                         site_detenteur=self.site)
        produit = Produit(nom="Riz", accession=autre, lot=self.commercial,
                          conditionnement="sac", prix=Decimal("1000"))
        with self.assertRaises(ValidationError):
            produit.clean()


class CycleDeLaCommande(TestCase):
    def setUp(self):
        self.site, self.accession, self.conservation, self.commercial = jeu_boutique()
        self.produit = produit_riz(self.accession, self.commercial, self.site)
        self.client_boutique = Client.objects.create(
            nom="Coopérative Tsiry", telephone="034 00 000 00")
        self.commande = Commande.objects.create(client=self.client_boutique,
                                                site_retrait=self.site)
        LigneCommande.objects.create(commande=self.commande, produit=self.produit,
                                     quantite=4)

    def test_le_numero_est_attribue_automatiquement(self):
        self.assertRegex(self.commande.numero, r"^BC-\d{4}-00001$")
        seconde = Commande.objects.create(client=self.client_boutique)
        self.assertRegex(seconde.numero, r"^BC-\d{4}-00002$")

    def test_le_total_suit_les_lignes(self):
        self.assertEqual(self.commande.sous_total, Decimal("18000"))
        self.commande.frais_livraison = Decimal("5000")
        self.assertEqual(self.commande.total, Decimal("23000"))

    def test_le_prix_est_fige_a_la_commande(self):
        """Un changement de tarif ne réécrit pas une commande déjà passée."""
        self.produit.prix = Decimal("6000")
        self.produit.save()
        self.assertEqual(self.commande.sous_total, Decimal("18000"))

    def test_une_commande_non_payee_ne_se_prepare_pas(self):
        with self.assertRaises(ValidationError):
            self.commande.preparer()
        self.commercial.refresh_from_db()
        self.assertEqual(self.commercial.quantite, Decimal("180"))

    def test_le_paiement_complet_fait_passer_la_commande_en_payee(self):
        self.commande.enregistrer_paiement(Paiement.Mode.MVOLA, Decimal("18000"),
                                           reference="MV-12345")
        self.commande.refresh_from_db()
        self.assertEqual(self.commande.statut, Commande.Statut.PAYEE)

    def test_un_paiement_partiel_laisse_la_commande_en_attente(self):
        self.commande.enregistrer_paiement(Paiement.Mode.MVOLA, Decimal("10000"))
        self.commande.refresh_from_db()
        self.assertEqual(self.commande.statut, Commande.Statut.ATTENTE_PAIEMENT)

    def test_la_preparation_sort_du_stock_commercial(self):
        """4 sacs de 5 kg retirent 20 kg du lot commercial, et seulement de celui-là."""
        self.commande.enregistrer_paiement(Paiement.Mode.MVOLA, Decimal("18000"))
        self.commande.preparer()
        self.commercial.refresh_from_db()
        self.conservation.refresh_from_db()
        self.assertEqual(self.commercial.quantite, Decimal("160"))
        self.assertEqual(self.conservation.quantite, Decimal("500"))
        mouvement = Mouvement.objects.get(lot=self.commercial)
        self.assertEqual(mouvement.type, Mouvement.Type.SORTIE)
        self.assertEqual(mouvement.reference, self.commande.numero)

    def test_un_stock_insuffisant_bloque_la_preparation_sans_rien_sortir(self):
        self.commercial.quantite = Decimal("10")
        self.commercial.save()
        self.commande.enregistrer_paiement(Paiement.Mode.MVOLA, Decimal("18000"))
        with self.assertRaises(ValidationError):
            self.commande.preparer()
        self.commercial.refresh_from_db()
        self.assertEqual(self.commercial.quantite, Decimal("10"))
        self.assertEqual(Mouvement.objects.count(), 0)


class DroitsBoutiqueApi(APITestCase):
    def setUp(self):
        self.site, self.accession, self.conservation, self.commercial = jeu_boutique()
        self.commercial_agent = Utilisateur.objects.create_user(
            "commercial", password="motdepasse-long-2026", role=Role.COMMERCIAL)
        self.curateur = Utilisateur.objects.create_user(
            "curateur", password="motdepasse-long-2026", role=Role.CURATEUR)

    def donnees_produit(self, lot):
        return {"nom": "Riz irrigué", "categorie": "SEMENCE", "domaine": "VEGETAL",
                "accession": self.accession.pk, "lot": lot.pk,
                "conditionnement": "sac de 5 kg", "quantite_par_unite": "5",
                "prix": "4500", "publie": True}

    def test_le_commercial_cree_un_produit(self):
        self.client.force_authenticate(self.commercial_agent)
        reponse = self.client.post("/api/produits/", self.donnees_produit(self.commercial))
        self.assertEqual(reponse.status_code, 201)

    def test_le_curateur_ne_gere_pas_la_boutique(self):
        self.client.force_authenticate(self.curateur)
        reponse = self.client.post("/api/produits/", self.donnees_produit(self.commercial))
        self.assertEqual(reponse.status_code, 403)

    def test_l_api_refuse_un_produit_sur_un_lot_de_conservation(self):
        self.client.force_authenticate(self.commercial_agent)
        reponse = self.client.post("/api/produits/", self.donnees_produit(self.conservation))
        self.assertEqual(reponse.status_code, 400)
        self.assertIn("commercial", str(reponse.data).lower())


class BoutiquePublique(APITestCase):
    def setUp(self):
        self.site, self.accession, self.conservation, self.commercial = jeu_boutique()
        self.produit = produit_riz(self.accession, self.commercial, self.site)

    def test_la_boutique_est_ouverte_sans_compte(self):
        reponse = self.client.get("/api/boutique/")
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(reponse.data["count"], 1)

    def test_le_lot_et_les_quantites_ne_sont_pas_publies(self):
        fiche = self.client.get("/api/boutique/").data["results"][0]
        self.assertNotIn("lot", fiche)
        self.assertNotIn("stock_disponible", fiche)
        self.assertIn("en_stock", fiche)

    def test_un_produit_non_publie_reste_invisible(self):
        self.produit.publie = False
        self.produit.save()
        self.assertEqual(self.client.get("/api/boutique/").data["count"], 0)


class CommandeDepuisLaBoutique(APITestCase):
    """Un visiteur commande sans compte."""

    def setUp(self):
        self.site, self.accession, self.conservation, self.commercial = jeu_boutique()
        self.produit = produit_riz(self.accession, self.commercial, self.site)
        self.non_publie = produit_riz(self.accession, self.commercial, self.site,
                                      nom="Produit en préparation", publie=False)

    def panier(self, **options):
        donnees = {"nom": "Coopérative Tsiry", "telephone": "034 12 345 67",
                   "email": "tsiry@example.mg", "type_client": "COOPERATIVE",
                   "mode_retrait": "STATION", "site_retrait": self.site.pk,
                   "mode_paiement": "MVOLA",
                   "lignes": [{"produit": self.produit.pk, "quantite": 2}]}
        donnees.update(options)
        return donnees

    def test_un_visiteur_commande_sans_compte(self):
        reponse = self.client.post("/api/boutique/commander/", self.panier(), format="json")
        self.assertEqual(reponse.status_code, 201)
        self.assertRegex(reponse.data["numero"], r"^BC-\d{4}-\d{5}$")
        self.assertEqual(Decimal(reponse.data["total"]), Decimal("9000"))

    def test_le_paiement_reste_a_confirmer(self):
        """Aucune passerelle réelle : l'encaissement est confirmé en back office."""
        self.client.post("/api/boutique/commander/", self.panier(), format="json")
        commande = Commande.objects.get()
        self.assertEqual(commande.statut, Commande.Statut.ATTENTE_PAIEMENT)
        self.assertEqual(commande.paiements.get().statut, Paiement.Statut.ATTENTE)
        self.assertEqual(commande.montant_paye, Decimal("0"))

    def test_un_produit_non_publie_ne_se_commande_pas(self):
        reponse = self.client.post("/api/boutique/commander/", self.panier(
            lignes=[{"produit": self.non_publie.pk, "quantite": 1}]), format="json")
        self.assertEqual(reponse.status_code, 400)

    def test_on_ne_commande_pas_plus_que_le_stock(self):
        reponse = self.client.post("/api/boutique/commander/", self.panier(
            lignes=[{"produit": self.produit.pk, "quantite": 500}]), format="json")
        self.assertEqual(reponse.status_code, 400)
        self.assertIn("disponible", str(reponse.data))
        self.assertEqual(Commande.objects.count(), 0)

    def test_une_precommande_passe_sans_stock(self):
        futur = Produit.objects.create(nom="Plants à venir", conditionnement="plateau de 40",
                                       prix=Decimal("9000"), publie=True, precommande=True)
        reponse = self.client.post("/api/boutique/commander/", self.panier(
            lignes=[{"produit": futur.pk, "quantite": 10}]), format="json")
        self.assertEqual(reponse.status_code, 201)

    def test_le_retrait_en_station_exige_un_site(self):
        reponse = self.client.post("/api/boutique/commander/", self.panier(
            site_retrait=None), format="json")
        self.assertEqual(reponse.status_code, 400)

    def test_la_livraison_exige_une_adresse(self):
        reponse = self.client.post("/api/boutique/commander/", self.panier(
            mode_retrait="LIVRAISON", site_retrait=None), format="json")
        self.assertEqual(reponse.status_code, 400)

    def test_le_client_est_reconnu_a_son_telephone(self):
        self.client.post("/api/boutique/commander/", self.panier(), format="json")
        self.client.post("/api/boutique/commander/", self.panier(), format="json")
        self.assertEqual(Client.objects.count(), 1)
        self.assertEqual(Commande.objects.count(), 2)

    def test_le_suivi_demande_le_telephone(self):
        reponse = self.client.post("/api/boutique/commander/", self.panier(), format="json")
        numero = reponse.data["numero"]
        self.assertEqual(self.client.get(f"/api/boutique/suivi/{numero}/").status_code, 400)
        mauvais = self.client.get(f"/api/boutique/suivi/{numero}/?telephone=034 99 999 99")
        self.assertEqual(mauvais.status_code, 404)
        bon = self.client.get(f"/api/boutique/suivi/{numero}/?telephone=034 12 345 67")
        self.assertEqual(bon.status_code, 200)
        self.assertEqual(bon.data["numero"], numero)

    def test_les_points_de_retrait_sont_publics(self):
        reponse = self.client.get("/api/boutique/points-de-retrait/")
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(reponse.data[0]["nom"], "Station d'Antsirabe")
