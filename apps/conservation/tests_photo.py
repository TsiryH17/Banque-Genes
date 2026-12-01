"""La photo d'une accession : envoi, affichage, et ce qui reste confidentiel."""
from io import BytesIO

from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image
from rest_framework.test import APITestCase

from apps.conservation.models import Accession
from apps.conservation.tests import jeu_minimal
from apps.core.models import Role, Utilisateur


def image_test(nom="grain.png"):
    tampon = BytesIO()
    Image.new("RGB", (40, 40), (200, 160, 60)).save(tampon, format="PNG")
    tampon.seek(0)
    return SimpleUploadedFile(nom, tampon.read(), content_type="image/png")


class PhotoAccession(APITestCase):
    def setUp(self):
        self.site, self.emplacement, self.taxon, self.accession = jeu_minimal()
        self.curateur = Utilisateur.objects.create_user(
            "curateur", password="motdepasse-long-2026", role=Role.CURATEUR)
        self.technicien = Utilisateur.objects.create_user(
            "technicien", password="motdepasse-long-2026", role=Role.TECHNICIEN)

    def tearDown(self):
        for accession in Accession.objects.exclude(photo=""):
            accession.photo.delete(save=False)

    def test_le_curateur_envoie_une_photo(self):
        self.client.force_authenticate(self.curateur)
        reponse = self.client.patch(f"/api/accessions/{self.accession.pk}/",
                                    {"photo": image_test()}, format="multipart")
        self.assertEqual(reponse.status_code, 200, reponse.data)
        self.assertTrue(reponse.data["photo"].endswith(".png"))

    def test_le_technicien_n_envoie_pas_de_photo(self):
        self.client.force_authenticate(self.technicien)
        reponse = self.client.patch(f"/api/accessions/{self.accession.pk}/",
                                    {"photo": image_test()}, format="multipart")
        self.assertEqual(reponse.status_code, 403)

    def test_un_fichier_qui_n_est_pas_une_image_est_refuse(self):
        self.client.force_authenticate(self.curateur)
        faux = SimpleUploadedFile("note.txt", b"ceci n'est pas une image",
                                  content_type="text/plain")
        reponse = self.client.patch(f"/api/accessions/{self.accession.pk}/",
                                    {"photo": faux}, format="multipart")
        self.assertEqual(reponse.status_code, 400)

    def test_la_photo_sort_au_catalogue_public_sans_le_lieu_de_collecte(self):
        self.client.force_authenticate(self.curateur)
        self.client.patch(f"/api/accessions/{self.accession.pk}/",
                          {"photo": image_test()}, format="multipart")
        self.accession.refresh_from_db()
        self.accession.visible_catalogue = True
        self.accession.lieu_collecte = "Vakinankaratra"
        self.accession.save()

        self.client.force_authenticate(None)
        fiche = self.client.get("/api/catalogue/").data["results"][0]
        self.assertIn("photo", fiche)
        self.assertTrue(fiche["photo"])
        self.assertNotIn("lieu_collecte", fiche)
