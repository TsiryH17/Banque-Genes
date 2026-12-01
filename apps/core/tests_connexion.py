from django.test import TestCase
from apps.core.models import Role, Utilisateur


class DerniereConnexion(TestCase):
    def test_la_connexion_par_jeton_date_la_derniere_connexion(self):
        Utilisateur.objects.create_user(username="aina", password="motdepasse-long-2026",
                                        role=Role.CURATEUR)
        self.assertIsNone(Utilisateur.objects.get(username="aina").last_login)
        reponse = self.client.post("/api/auth/token/",
                                   {"username": "aina", "password": "motdepasse-long-2026"},
                                   content_type="application/json")
        self.assertEqual(reponse.status_code, 200)
        self.assertIsNotNone(Utilisateur.objects.get(username="aina").last_login)
