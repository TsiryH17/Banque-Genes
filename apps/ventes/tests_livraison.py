"""Frais de livraison, facture PDF et messages au client."""
from decimal import Decimal

from django.core import mail
from rest_framework.test import APITestCase

from apps.ventes.models import Commande, Paiement, ZoneLivraison
from apps.ventes.tests import jeu_boutique, produit_riz


class FraisDeLivraison(APITestCase):
    def setUp(self):
        self.site, self.accession, self.conservation, self.commercial = jeu_boutique()
        self.produit = produit_riz(self.accession, self.commercial, self.site)
        self.zone = ZoneLivraison.objects.create(
            nom="Vakinankaratra", regions=["Vakinankaratra"], frais=Decimal("15000"))

    def panier(self, **options):
        donnees = {"nom": "Coopérative Tsiry", "telephone": "034 12 345 67",
                   "email": "tsiry@example.mg", "mode_retrait": "STATION",
                   "site_retrait": self.site.pk, "mode_paiement": "MVOLA",
                   "lignes": [{"produit": self.produit.pk, "quantite": 2}]}
        donnees.update(options)
        return donnees

    def test_les_zones_sont_publiques(self):
        reponse = self.client.get("/api/boutique/zones-livraison/")
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(reponse.data[0]["nom"], "Vakinankaratra")

    def test_le_retrait_en_station_est_gratuit(self):
        self.client.post("/api/boutique/commander/", self.panier(), format="json")
        commande = Commande.objects.get()
        self.assertEqual(commande.frais_livraison, Decimal("0"))
        self.assertEqual(commande.total, Decimal("9000"))

    def test_la_livraison_ajoute_les_frais_de_la_zone(self):
        self.client.post("/api/boutique/commander/", self.panier(
            mode_retrait="LIVRAISON", site_retrait=None,
            adresse_livraison="Lot 12, Antsirabe", zone_livraison=self.zone.pk),
            format="json")
        commande = Commande.objects.get()
        self.assertEqual(commande.frais_livraison, Decimal("15000"))
        self.assertEqual(commande.total, Decimal("24000"))

    def test_la_livraison_sans_zone_est_refusee(self):
        reponse = self.client.post("/api/boutique/commander/", self.panier(
            mode_retrait="LIVRAISON", site_retrait=None,
            adresse_livraison="Lot 12, Antsirabe"), format="json")
        self.assertEqual(reponse.status_code, 400)
        self.assertIn("zone_livraison", reponse.data)

    def test_passer_en_retrait_efface_les_frais(self):
        """Changer d'avis ne doit pas laisser traîner des frais de livraison."""
        commande = Commande.objects.create(
            client=self.zone.commandes.model.client.field.related_model.objects.create(
                nom="X", telephone="034 00 000 00"),
            mode_retrait=Commande.Retrait.LIVRAISON, zone_livraison=self.zone)
        self.assertEqual(commande.frais_livraison, Decimal("15000"))
        commande.mode_retrait = Commande.Retrait.STATION
        commande.save()
        self.assertEqual(commande.frais_livraison, Decimal("0"))
        self.assertIsNone(commande.zone_livraison)


class FactureEtMessages(APITestCase):
    def setUp(self):
        self.site, self.accession, self.conservation, self.commercial = jeu_boutique()
        self.produit = produit_riz(self.accession, self.commercial, self.site)
        mail.outbox = []

    def commander(self):
        return self.client.post("/api/boutique/commander/", {
            "nom": "Coopérative Tsiry", "telephone": "034 12 345 67",
            "email": "tsiry@example.mg", "mode_retrait": "STATION",
            "site_retrait": self.site.pk, "mode_paiement": "MVOLA",
            "lignes": [{"produit": self.produit.pk, "quantite": 2}]}, format="json")

    def test_le_client_recoit_un_courriel_a_la_commande(self):
        reponse = self.commander()
        self.assertEqual(reponse.status_code, 201)
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn(reponse.data["numero"], mail.outbox[0].subject)
        self.assertEqual(mail.outbox[0].to, ["tsiry@example.mg"])

    def test_une_commande_sans_courriel_passe_quand_meme(self):
        reponse = self.client.post("/api/boutique/commander/", {
            "nom": "Sans courriel", "telephone": "034 77 777 77",
            "mode_retrait": "STATION", "site_retrait": self.site.pk,
            "mode_paiement": "AU_RETRAIT",
            "lignes": [{"produit": self.produit.pk, "quantite": 1}]}, format="json")
        self.assertEqual(reponse.status_code, 201)
        self.assertEqual(len(mail.outbox), 0)

    def test_le_client_telecharge_sa_facture_avec_son_telephone(self):
        numero = self.commander().data["numero"]
        reponse = self.client.get(
            f"/api/boutique/suivi/{numero}/?telephone=034 12 345 67&pdf=1")
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(reponse["Content-Type"], "application/pdf")
        self.assertTrue(reponse.content.startswith(b"%PDF"))

    def test_la_facture_n_est_pas_accessible_sans_le_bon_telephone(self):
        numero = self.commander().data["numero"]
        reponse = self.client.get(
            f"/api/boutique/suivi/{numero}/?telephone=034 99 999 99&pdf=1")
        self.assertEqual(reponse.status_code, 404)

    def test_la_facture_porte_la_mention_acquittee_une_fois_payee(self):
        from apps.ventes.documents import facture_commande
        self.commander()
        commande = Commande.objects.get()
        avant = facture_commande(commande).read()
        commande.enregistrer_paiement(Paiement.Mode.MVOLA, commande.total)
        apres = facture_commande(commande).read()
        self.assertNotEqual(avant, apres)
        self.assertTrue(apres.startswith(b"%PDF"))
