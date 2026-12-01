"""Demande d'accès : elle ne doit jamais ouvrir quoi que ce soit toute seule."""
from unittest.mock import patch

from django.core import mail
from django.core.cache import cache
from django.test import override_settings
from rest_framework.throttling import SimpleRateThrottle
from rest_framework.test import APITestCase

from apps.core.models import JournalAudit, Role, Utilisateur

DEMANDE = {
    "username": "rakoto.aina",
    "first_name": "Aina",
    "last_name": "Rakoto",
    "email": "aina@fofifa.mg",
    "telephone": "034 12 345 67",
    "fonction": "Technicienne au Département Recherches Rizicoles",
    "message_demande": "Je saisis les stocks de la chambre froide d'Antsirabe.",
    "mot_de_passe": "vary-lava-mena-2026",
}


class DeposerUneDemande(APITestCase):
    def setUp(self):
        cache.clear()   # le quota vit dans le cache, partagé par tous les tests
        self.admin = Utilisateur.objects.create_user(
            username="admin", password="motdepasse-long-2026", role=Role.ADMIN,
            email="admin@fofifa.mg")

    def _deposer(self, **extra):
        return self.client.post("/api/demande-acces/", {**DEMANDE, **extra},
                                format="json")

    def test_la_demande_ne_cree_aucun_acces(self):
        """Le cœur de la règle : un compte existe, il n'ouvre rien."""
        self.assertEqual(self._deposer().status_code, 201)
        demandeur = Utilisateur.objects.get(username="rakoto.aina")
        self.assertFalse(demandeur.is_active)
        self.assertTrue(demandeur.demande_en_attente)

    def test_impossible_de_se_connecter_avant_validation(self):
        self._deposer()
        reponse = self.client.post("/api/auth/token/",
                                   {"username": "rakoto.aina",
                                    "password": DEMANDE["mot_de_passe"]},
                                   format="json")
        self.assertEqual(reponse.status_code, 401)

    def test_le_demandeur_ne_choisit_pas_son_role(self):
        """Même en l'envoyant dans la requête : le champ n'existe pas pour lui."""
        self._deposer(role=Role.ADMIN)
        self.assertEqual(Utilisateur.objects.get(username="rakoto.aina").role,
                         Role.TECHNICIEN)

    def test_ni_son_perimetre_ni_son_statut(self):
        self._deposer(is_active=True, domaines=["VEGETAL"], demande_en_attente=False)
        demandeur = Utilisateur.objects.get(username="rakoto.aina")
        self.assertFalse(demandeur.is_active)
        self.assertEqual(demandeur.domaines, [])
        self.assertTrue(demandeur.demande_en_attente)

    def test_l_administrateur_est_prevenu(self):
        self._deposer()
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("admin@fofifa.mg", mail.outbox[0].to)
        self.assertIn("Recherches Rizicoles", mail.outbox[0].body)

    def test_un_identifiant_deja_pris_est_refuse(self):
        Utilisateur.objects.create_user(username="rakoto.aina",
                                        password="motdepasse-long-2026")
        reponse = self._deposer()
        self.assertEqual(reponse.status_code, 400)
        self.assertIn("déjà pris", str(reponse.data))

    def test_un_courriel_deja_connu_est_refuse(self):
        Utilisateur.objects.create_user(username="autre", email="aina@fofifa.mg",
                                        password="motdepasse-long-2026")
        self.assertEqual(self._deposer().status_code, 400)

    def test_un_mot_de_passe_faible_est_refuse(self):
        self.assertEqual(self._deposer(mot_de_passe="motdepasse").status_code, 400)

    def test_la_fonction_est_obligatoire(self):
        """Sans elle, l'administrateur ne peut pas décider du rôle."""
        self.assertEqual(self._deposer(fonction="").status_code, 400)

    @override_settings(DOMAINES_COURRIEL_AUTORISES=["fofifa.mg"])
    def test_le_filtre_de_domaine_ecarte_les_adresses_etrangeres(self):
        self.assertEqual(self._deposer(email="aina@exemple.com").status_code, 400)
        self.assertEqual(self._deposer(email="aina@fofifa.mg").status_code, 201)


class ValiderUneDemande(APITestCase):
    def setUp(self):
        cache.clear()
        self.admin = Utilisateur.objects.create_user(
            username="admin", password="motdepasse-long-2026", role=Role.ADMIN,
            email="admin@fofifa.mg")
        self.client.post("/api/demande-acces/", DEMANDE, format="json")
        self.demandeur = Utilisateur.objects.get(username="rakoto.aina")
        mail.outbox.clear()
        self.client.force_authenticate(self.admin)

    def test_la_validation_ouvre_l_acces_avec_le_role_choisi_par_l_admin(self):
        reponse = self.client.post(
            f"/api/utilisateurs/{self.demandeur.pk}/valider-acces/",
            {"role": Role.TECHNICIEN, "domaines": ["VEGETAL"]}, format="json")
        self.assertEqual(reponse.status_code, 200)

        self.demandeur.refresh_from_db()
        self.assertTrue(self.demandeur.is_active)
        self.assertFalse(self.demandeur.demande_en_attente)
        self.assertEqual(self.demandeur.domaines, ["VEGETAL"])

    def test_le_mot_de_passe_choisi_au_depot_fonctionne_apres_validation(self):
        """Rien à se transmettre : c'est l'intérêt de laisser l'agent le choisir."""
        self.client.post(f"/api/utilisateurs/{self.demandeur.pk}/valider-acces/",
                         {"role": Role.TECHNICIEN}, format="json")
        self.client.force_authenticate(None)
        reponse = self.client.post("/api/auth/token/",
                                   {"username": "rakoto.aina",
                                    "password": DEMANDE["mot_de_passe"]},
                                   format="json")
        self.assertEqual(reponse.status_code, 200)

    def test_la_validation_est_tracee_et_annoncee(self):
        self.client.post(f"/api/utilisateurs/{self.demandeur.pk}/valider-acces/",
                         {"role": Role.CURATEUR}, format="json")
        self.assertTrue(JournalAudit.objects.filter(action="VALIDATION").exists())
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("aina@fofifa.mg", mail.outbox[0].to)

    def test_une_demande_ne_se_valide_pas_deux_fois(self):
        self.client.post(f"/api/utilisateurs/{self.demandeur.pk}/valider-acces/",
                         {"role": Role.TECHNICIEN}, format="json")
        reponse = self.client.post(
            f"/api/utilisateurs/{self.demandeur.pk}/valider-acces/",
            {"role": Role.ADMIN}, format="json")
        self.assertEqual(reponse.status_code, 400)

    def test_le_refus_efface_la_demande_mais_garde_la_trace(self):
        reponse = self.client.post(
            f"/api/utilisateurs/{self.demandeur.pk}/refuser-acces/",
            {"motif": "Cette personne ne fait pas partie du FOFIFA."}, format="json")
        self.assertEqual(reponse.status_code, 204)
        self.assertFalse(Utilisateur.objects.filter(username="rakoto.aina").exists())

        trace = JournalAudit.objects.filter(action="VALIDATION").first()
        self.assertIn("refusée", trace.libelle)
        self.assertIn("ne fait pas partie", trace.details["motif"])
        self.assertEqual(len(mail.outbox), 1)

    def test_un_refus_sans_motif_est_impossible(self):
        reponse = self.client.post(
            f"/api/utilisateurs/{self.demandeur.pk}/refuser-acces/",
            {"motif": ""}, format="json")
        self.assertEqual(reponse.status_code, 400)

    def test_un_curateur_ne_valide_pas_les_demandes(self):
        curateur = Utilisateur.objects.create_user(
            username="curateur", password="motdepasse-long-2026", role=Role.CURATEUR)
        self.client.force_authenticate(curateur)
        reponse = self.client.post(
            f"/api/utilisateurs/{self.demandeur.pk}/valider-acces/",
            {"role": Role.ADMIN}, format="json")
        self.assertEqual(reponse.status_code, 403)

    def test_les_demandes_ne_se_melangent_pas_aux_comptes(self):
        comptes = self.client.get("/api/utilisateurs/").data["results"]
        self.assertNotIn("rakoto.aina", [c["username"] for c in comptes])

        attente = self.client.get("/api/utilisateurs/?en_attente=1").data["results"]
        self.assertEqual([c["username"] for c in attente], ["rakoto.aina"])


class LimiterLesDemandes(APITestCase):
    """Le dépôt est la seule écriture ouverte à tous : elle doit être bridée."""

    def setUp(self):
        cache.clear()

    @patch.dict(SimpleRateThrottle.THROTTLE_RATES, {"demande_acces": "2/hour"})
    def test_au_dela_du_quota_la_demande_est_rejetee(self):
        """`override_settings` ne suffit pas : les quotas sont lus à l'import."""
        for rang in range(2):
            reponse = self.client.post(
                "/api/demande-acces/",
                {**DEMANDE, "username": f"agent{rang}", "email": f"a{rang}@fofifa.mg"},
                format="json")
            self.assertEqual(reponse.status_code, 201)

        reponse = self.client.post(
            "/api/demande-acces/",
            {**DEMANDE, "username": "agent9", "email": "a9@fofifa.mg"}, format="json")
        self.assertEqual(reponse.status_code, 429)


class LAdministrateurVoitCeQuIlFaut(APITestCase):
    """Il décide du rôle sur ce que la personne a déclaré : il doit le lire."""

    def setUp(self):
        cache.clear()
        self.admin = Utilisateur.objects.create_user(
            username="admin", password="motdepasse-long-2026", role=Role.ADMIN,
            email="admin@fofifa.mg")
        self.client.post("/api/demande-acces/", DEMANDE, format="json")
        self.client.force_authenticate(self.admin)

    def test_la_liste_des_demandes_porte_le_message_et_la_date(self):
        demande = self.client.get("/api/utilisateurs/?en_attente=1").data["results"][0]
        self.assertEqual(demande["fonction"], DEMANDE["fonction"])
        self.assertEqual(demande["message_demande"], DEMANDE["message_demande"])
        self.assertIsNotNone(demande["date_demande"])
