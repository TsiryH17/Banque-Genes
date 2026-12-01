"""Qui peut toucher aux référentiels."""
from rest_framework.test import APITestCase

from apps.core.models import Domaine, Role, Utilisateur
from apps.referentiels.models import Site, Taxon


class DroitsReferentiels(APITestCase):
    def setUp(self):
        self.curateur = Utilisateur.objects.create_user(
            "curateur", password="motdepasse-long-2026", role=Role.CURATEUR)
        self.technicien = Utilisateur.objects.create_user(
            "technicien", password="motdepasse-long-2026", role=Role.TECHNICIEN)
        self.direction = Utilisateur.objects.create_user(
            "direction", password="motdepasse-long-2026", role=Role.DIRECTION)

    def taxon(self, genre):
        return {"genre": genre, "espece": "sativa", "nom_commun": "Riz",
                "domaine": Domaine.VEGETAL}

    def test_le_curateur_declare_un_taxon_nouveau(self):
        """Une collecte peut rapporter une espèce absente du référentiel."""
        self.client.force_authenticate(self.curateur)
        reponse = self.client.post("/api/taxons/", self.taxon("Oryza"))
        self.assertEqual(reponse.status_code, 201)

    def test_le_technicien_ne_declare_pas_de_taxon(self):
        self.client.force_authenticate(self.technicien)
        reponse = self.client.post("/api/taxons/", self.taxon("Zea"))
        self.assertEqual(reponse.status_code, 403)

    def test_le_curateur_ne_cree_pas_de_site(self):
        """Ouvrir une station est une décision de la direction."""
        self.client.force_authenticate(self.curateur)
        reponse = self.client.post("/api/sites/", {"code": "X", "nom": "Station X"})
        self.assertEqual(reponse.status_code, 403)

    def test_la_direction_cree_un_site(self):
        self.client.force_authenticate(self.direction)
        reponse = self.client.post("/api/sites/", {"code": "X", "nom": "Station X"})
        self.assertEqual(reponse.status_code, 201)

    def test_un_taxon_sans_sous_taxon_est_accepte(self):
        """La plupart des taxons n'ont pas de sous-taxon : ne pas le réclamer."""
        self.client.force_authenticate(self.curateur)
        reponse = self.client.post("/api/taxons/", {
            "genre": "Manihot", "nom_commun": "Manioc", "domaine": Domaine.VEGETAL})
        self.assertEqual(reponse.status_code, 201, reponse.data)
        self.assertEqual(Taxon.objects.get(genre="Manihot").sous_taxon, "")

    def test_deux_fois_le_meme_taxon_est_refuse(self):
        self.client.force_authenticate(self.curateur)
        self.client.post("/api/taxons/", self.taxon("Oryza"))
        reponse = self.client.post("/api/taxons/", self.taxon("Oryza"))
        self.assertEqual(reponse.status_code, 400)

    def test_tout_le_monde_consulte_les_referentiels(self):
        Taxon.objects.create(genre="Oryza", espece="sativa", nom_commun="Riz")
        Site.objects.create(code="S1", nom="Station 1")
        self.client.force_authenticate(self.technicien)
        self.assertEqual(self.client.get("/api/taxons/").status_code, 200)
        self.assertEqual(self.client.get("/api/sites/").status_code, 200)
