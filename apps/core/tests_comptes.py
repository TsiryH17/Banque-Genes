"""Ouverture de comptes : ce que l'administrateur peut faire, et ce qu'il ne peut pas."""
from django.contrib.auth.hashers import check_password
from rest_framework.test import APITestCase

from apps.core.comptes import mot_de_passe_provisoire
from apps.core.models import JournalAudit, Role, Utilisateur


class MotDePasseProvisoire(APITestCase):
    def test_il_se_lit_a_voix_haute(self):
        """Il sera dicté au téléphone : ni i, ni l, ni 1, ni o, ni 0."""
        for _ in range(50):
            mot = mot_de_passe_provisoire()
            self.assertNotIn(set(mot), set("il1o0"))
            self.assertEqual(len(mot), 14)
            self.assertEqual(mot.count("-"), 2)

    def test_deux_tirages_diffèrent(self):
        tirages = {mot_de_passe_provisoire() for _ in range(200)}
        self.assertEqual(len(tirages), 200)


class OuvrirUnCompte(APITestCase):
    def setUp(self):
        self.admin = Utilisateur.objects.create_user(
            username="admin", password="motdepasse-long-2026", role=Role.ADMIN)
        self.client.force_authenticate(self.admin)

    def _creer(self, **extra):
        donnees = {"username": "rakoto.aina", "first_name": "Aina",
                   "last_name": "Rakoto", "email": "aina@fofifa.mg",
                   "role": Role.CURATEUR}
        donnees.update(extra)
        return self.client.post("/api/utilisateurs/", donnees, format="json")

    def test_le_mot_de_passe_provisoire_n_est_donne_qu_a_la_creation(self):
        reponse = self._creer()
        self.assertEqual(reponse.status_code, 201)
        provisoire = reponse.data["mot_de_passe_provisoire"]
        self.assertTrue(provisoire)

        nouveau = Utilisateur.objects.get(username="rakoto.aina")
        self.assertTrue(nouveau.check_password(provisoire))
        # Et il n'apparaît nulle part ailleurs.
        self.assertNotIn(provisoire, str(JournalAudit.objects.values_list("details")))
        liste = self.client.get("/api/utilisateurs/")
        self.assertNotIn("mot_de_passe_provisoire", str(liste.data))

    def test_le_nouveau_compte_doit_changer_son_mot_de_passe(self):
        self._creer()
        self.assertTrue(Utilisateur.objects.get(
            username="rakoto.aina").doit_changer_mot_de_passe)

    def test_la_creation_est_tracee(self):
        self._creer()
        self.assertTrue(JournalAudit.objects.filter(modele="Utilisateur").exists())

    def test_un_identifiant_avec_espace_est_refuse(self):
        reponse = self._creer(username="rakoto aina")
        self.assertEqual(reponse.status_code, 400)

    def test_un_identifiant_accentue_est_refuse(self):
        """Il se tape au clavier à chaque connexion : pas d'accent."""
        reponse = self._creer(username="rakotoé")
        self.assertEqual(reponse.status_code, 400)

    def test_l_identifiant_est_mis_en_minuscules(self):
        self._creer(username="Rakoto.Aina")
        self.assertTrue(Utilisateur.objects.filter(username="rakoto.aina").exists())

    def test_un_compte_ne_se_supprime_pas(self):
        self._creer()
        cible = Utilisateur.objects.get(username="rakoto.aina")
        reponse = self.client.delete(f"/api/utilisateurs/{cible.pk}/")
        self.assertEqual(reponse.status_code, 400)
        self.assertIn("journal", reponse.data["detail"])
        self.assertTrue(Utilisateur.objects.filter(pk=cible.pk).exists())

    def test_seul_un_administrateur_ouvre_un_compte(self):
        curateur = Utilisateur.objects.create_user(
            username="curateur", password="motdepasse-long-2026", role=Role.CURATEUR)
        self.client.force_authenticate(curateur)
        self.assertEqual(self._creer().status_code, 403)


class ProtegerLAcces(APITestCase):
    def setUp(self):
        self.admin = Utilisateur.objects.create_user(
            username="admin", password="motdepasse-long-2026", role=Role.ADMIN)
        self.client.force_authenticate(self.admin)

    def test_on_ne_se_retire_pas_son_propre_acces(self):
        reponse = self.client.patch(f"/api/utilisateurs/{self.admin.pk}/",
                                    {"role": Role.TECHNICIEN}, format="json")
        self.assertEqual(reponse.status_code, 400)

    def test_le_dernier_administrateur_ne_se_degrade_pas(self):
        """Sinon plus personne ne peut ouvrir de compte, et il faut la ligne de commande."""
        second = Utilisateur.objects.create_user(
            username="admin2", password="motdepasse-long-2026", role=Role.ADMIN)
        self.client.force_authenticate(second)
        reponse = self.client.patch(f"/api/utilisateurs/{self.admin.pk}/",
                                    {"is_active": False}, format="json")
        self.assertEqual(reponse.status_code, 200)

        # Il n'en reste qu'un : celui-là ne peut plus être retiré.
        self.client.force_authenticate(second)
        reponse = self.client.patch(f"/api/utilisateurs/{second.pk}/",
                                    {"role": Role.DIRECTION}, format="json")
        self.assertEqual(reponse.status_code, 400)


class ChangerSonMotDePasse(APITestCase):
    def setUp(self):
        self.utilisateur = Utilisateur.objects.create_user(
            username="aina", password="provisoire-2026-xyz", role=Role.CURATEUR,
            doit_changer_mot_de_passe=True)
        self.client.force_authenticate(self.utilisateur)

    def _changer(self, ancien, nouveau):
        return self.client.post("/api/utilisateurs/changer-mot-de-passe/",
                                {"ancien": ancien, "nouveau": nouveau}, format="json")

    def test_le_changement_leve_l_obligation(self):
        reponse = self._changer("provisoire-2026-xyz", "vary-lava-mena-2026")
        self.assertEqual(reponse.status_code, 200)
        self.utilisateur.refresh_from_db()
        self.assertFalse(self.utilisateur.doit_changer_mot_de_passe)
        self.assertTrue(self.utilisateur.check_password("vary-lava-mena-2026"))

    def test_sans_l_ancien_mot_de_passe_rien_ne_change(self):
        reponse = self._changer("je-ne-sais-pas", "vary-lava-mena-2026")
        self.assertEqual(reponse.status_code, 400)
        self.utilisateur.refresh_from_db()
        self.assertTrue(self.utilisateur.check_password("provisoire-2026-xyz"))

    def test_un_mot_de_passe_trop_court_est_refuse(self):
        self.assertEqual(self._changer("provisoire-2026-xyz", "court").status_code, 400)

    def test_un_mot_de_passe_courant_est_refuse(self):
        self.assertEqual(
            self._changer("provisoire-2026-xyz", "motdepasse").status_code, 400)

    def test_le_meme_mot_de_passe_est_refuse(self):
        self.assertEqual(
            self._changer("provisoire-2026-xyz", "provisoire-2026-xyz").status_code, 400)


class ReinitialiserUnMotDePasse(APITestCase):
    def setUp(self):
        self.admin = Utilisateur.objects.create_user(
            username="admin", password="motdepasse-long-2026", role=Role.ADMIN)
        self.oublieux = Utilisateur.objects.create_user(
            username="aina", password="ancien-mot-de-passe-2026", role=Role.CURATEUR)
        self.client.force_authenticate(self.admin)

    def test_un_nouveau_provisoire_remplace_l_ancien(self):
        reponse = self.client.post(
            f"/api/utilisateurs/{self.oublieux.pk}/reinitialiser-mot-de-passe/")
        self.assertEqual(reponse.status_code, 200)
        provisoire = reponse.data["mot_de_passe_provisoire"]

        self.oublieux.refresh_from_db()
        self.assertTrue(self.oublieux.check_password(provisoire))
        self.assertFalse(self.oublieux.check_password("ancien-mot-de-passe-2026"))
        self.assertTrue(self.oublieux.doit_changer_mot_de_passe)

    def test_un_curateur_ne_reinitialise_pas_les_autres(self):
        self.client.force_authenticate(self.oublieux)
        reponse = self.client.post(
            f"/api/utilisateurs/{self.admin.pk}/reinitialiser-mot-de-passe/")
        self.assertEqual(reponse.status_code, 403)
