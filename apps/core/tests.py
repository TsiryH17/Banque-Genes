"""Journal d'audit : ce qu'il enregistre, et comment il se lit."""
from rest_framework.test import APITestCase

from apps.core.models import JournalAudit, Role, Utilisateur


class LectureDuJournal(APITestCase):
    def setUp(self):
        self.agent = Utilisateur.objects.create_user(
            "curateur", password="motdepasse-long-2026", role=Role.CURATEUR,
            first_name="Aina", last_name="Rakoto")
        JournalAudit.objects.create(
            utilisateur=self.agent, action=JournalAudit.Action.SORTIE,
            modele="Lot", objet_id="1", libelle="RIZ-00001 · L-01")
        JournalAudit.objects.create(
            utilisateur=None, action=JournalAudit.Action.CREATION,
            modele="Commande", objet_id="2", libelle="Commande boutique BC-2026-00001")

    def test_une_action_d_agent_porte_son_nom(self):
        self.client.force_authenticate(self.agent)
        entrees = self.client.get("/api/journal/?action=SORTIE").data["results"]
        self.assertEqual(entrees[0]["utilisateur_nom"], "Aina Rakoto")

    def test_une_action_de_visiteur_n_invente_pas_de_nom(self):
        """Une commande passée sans compte n'a pas d'agent : le champ reste vide."""
        self.client.force_authenticate(self.agent)
        entrees = self.client.get("/api/journal/?action=CREATION").data["results"]
        self.assertEqual(entrees[0]["utilisateur_nom"], "")

    def test_le_journal_ne_se_modifie_pas(self):
        entree = JournalAudit.objects.first()
        entree.libelle = "falsifié"
        with self.assertRaises(ValueError):
            entree.save()

    def test_le_technicien_ne_lit_pas_le_journal(self):
        technicien = Utilisateur.objects.create_user(
            "technicien", password="motdepasse-long-2026", role=Role.TECHNICIEN)
        self.client.force_authenticate(technicien)
        self.assertEqual(self.client.get("/api/journal/").status_code, 403)

    def test_le_journal_s_ecrit_en_lecture_seule_par_l_api(self):
        self.client.force_authenticate(self.agent)
        reponse = self.client.post("/api/journal/", {
            "action": "CREATION", "modele": "Lot", "libelle": "inventé"})
        self.assertIn(reponse.status_code, (403, 405))
