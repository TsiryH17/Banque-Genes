"""La photo d'un produit de la boutique."""
from rest_framework.test import APITestCase

from apps.conservation.tests_photo import image_test
from apps.core.models import Role, Utilisateur
from apps.ventes.models import Produit
from apps.ventes.tests import jeu_boutique, produit_riz


class PhotoProduit(APITestCase):
    def setUp(self):
        self.site, self.accession, self.conservation, self.commercial = jeu_boutique()
        self.produit = produit_riz(self.accession, self.commercial, self.site)
        self.agent = Utilisateur.objects.create_user(
            "commercial", password="motdepasse-long-2026", role=Role.COMMERCIAL)

    def tearDown(self):
        for produit in Produit.objects.exclude(photo=""):
            produit.photo.delete(save=False)

    def test_le_commercial_envoie_une_photo(self):
        self.client.force_authenticate(self.agent)
        reponse = self.client.patch(f"/api/produits/{self.produit.pk}/",
                                    {"photo": image_test("sac.png")}, format="multipart")
        self.assertEqual(reponse.status_code, 200, reponse.data)

    def test_la_photo_apparait_dans_la_boutique_publique(self):
        self.client.force_authenticate(self.agent)
        self.client.patch(f"/api/produits/{self.produit.pk}/",
                          {"photo": image_test("sac.png")}, format="multipart")
        self.client.force_authenticate(None)
        fiche = self.client.get("/api/boutique/").data["results"][0]
        self.assertTrue(fiche["photo"])
        self.assertNotIn("lot", fiche)
