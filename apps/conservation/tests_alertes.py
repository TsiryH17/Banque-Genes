"""Alertes hebdomadaires : ce qui doit remonter, et ce qui ne doit pas."""
import datetime
from decimal import Decimal

from django.core import mail
from django.test import TestCase
from django.utils import timezone

from apps.conservation.alertes import (alertes_de, envoyer_alertes, lots_a_tester,
                                       lots_bloques, regenerations_en_retard)
from apps.conservation.models import Accession, Lot, Regeneration
from apps.conservation.tests import jeu_minimal
from apps.core.models import Domaine, Role, Utilisateur
from apps.referentiels.models import Site, Taxon, TypeConservation, Emplacement


class AlertesCurateur(TestCase):
    def setUp(self):
        self.site, self.emplacement, self.taxon, self.accession = jeu_minimal()
        self.curateur = Utilisateur.objects.create_user(
            username="curateur", password="motdepasse-long-2026", role=Role.CURATEUR,
            email="curateur@fofifa.mg", first_name="Aina", last_name="Rakoto")
        self.aujourdhui = timezone.localdate()

    def _lot(self, code, **kwargs):
        defauts = dict(accession=self.accession, emplacement=self.emplacement,
                       quantite=Decimal("500"), unite=Lot.Unite.GRAINES,
                       usage=Lot.Usage.CONSERVATION)
        defauts.update(kwargs)
        return Lot.objects.create(code=code, **defauts)

    def test_un_lot_jamais_teste_remonte(self):
        self._lot("L-NEUF", date_dernier_test=None)
        self.assertEqual([l.code for l in lots_a_tester(self.curateur)], ["L-NEUF"])

    def test_un_lot_teste_recemment_ne_remonte_pas(self):
        self._lot("L-FRAIS", date_dernier_test=self.aujourdhui, dernier_taux=90)
        self.assertEqual(lots_a_tester(self.curateur), [])

    def test_un_lot_commercial_doit_etre_teste_aussi(self):
        """Vendre un sachet sans taux de germination connu n'est pas acceptable."""
        self._lot("L-VENTE", usage=Lot.Usage.COMMERCIAL, date_dernier_test=None)
        self.assertIn("L-VENTE", [l.code for l in lots_a_tester(self.curateur)])

    def test_un_lot_sous_le_seuil_remonte_comme_bloque(self):
        self._lot("L-FAIBLE", dernier_taux=40, date_dernier_test=self.aujourdhui)
        self.assertEqual([l.code for l in lots_bloques(self.curateur)], ["L-FAIBLE"])

    def test_un_lot_bloque_avec_regeneration_lancee_ne_remonte_plus(self):
        """Le curateur a déjà agi : le lui redire chaque semaine use l'alerte."""
        lot = self._lot("L-FAIBLE", dernier_taux=40, date_dernier_test=self.aujourdhui)
        Regeneration.objects.create(lot_source=lot, campagne="2026-2027",
                                    statut=Regeneration.Statut.PLANIFIEE)
        self.assertEqual(lots_bloques(self.curateur), [])

    def test_une_regeneration_dont_le_semis_est_passe_remonte(self):
        lot = self._lot("L-SRC", dernier_taux=90, date_dernier_test=self.aujourdhui)
        Regeneration.objects.create(lot_source=lot, campagne="2025-2026",
                                    statut=Regeneration.Statut.PLANIFIEE,
                                    date_semis=self.aujourdhui - datetime.timedelta(days=30))
        self.assertEqual(len(regenerations_en_retard(self.curateur)), 1)

    def test_une_regeneration_terminee_ne_remonte_pas(self):
        lot = self._lot("L-SRC", dernier_taux=90, date_dernier_test=self.aujourdhui)
        Regeneration.objects.create(lot_source=lot, campagne="2025-2026",
                                    statut=Regeneration.Statut.TERMINEE,
                                    date_semis=self.aujourdhui - datetime.timedelta(days=300))
        self.assertEqual(regenerations_en_retard(self.curateur), [])


class PerimetreDesAlertes(TestCase):
    """Un curateur ne doit jamais être alerté sur un site qui n'est pas le sien."""

    def setUp(self):
        self.site, self.emplacement, self.taxon, self.accession = jeu_minimal()
        autre_site = Site.objects.create(code="AUTRE", nom="Station d'ailleurs")
        autre_emplacement = Emplacement.objects.create(
            site=autre_site, code="CF9", type_conservation=TypeConservation.CHAMBRE_FROIDE)
        autre_accession = Accession.objects.create(
            numero="MAIS-00001", taxon=self.taxon, site_detenteur=autre_site,
            domaine=Domaine.VEGETAL)
        Lot.objects.create(accession=self.accession, code="L-MIEN",
                           emplacement=self.emplacement, quantite=Decimal("500"),
                           unite=Lot.Unite.GRAINES, dernier_taux=40,
                           date_dernier_test=timezone.localdate())
        Lot.objects.create(accession=autre_accession, code="L-AILLEURS",
                           emplacement=autre_emplacement, quantite=Decimal("500"),
                           unite=Lot.Unite.GRAINES, dernier_taux=40,
                           date_dernier_test=timezone.localdate())
        self.curateur = Utilisateur.objects.create_user(
            username="curateur", password="motdepasse-long-2026", role=Role.CURATEUR,
            email="curateur@fofifa.mg")
        self.curateur.sites.add(self.site)

    def test_le_curateur_ne_voit_que_son_site(self):
        self.assertEqual([l.code for l in lots_bloques(self.curateur)], ["L-MIEN"])

    def test_la_direction_voit_les_deux(self):
        direction = Utilisateur.objects.create_user(
            username="direction", password="motdepasse-long-2026", role=Role.DIRECTION,
            email="direction@fofifa.mg")
        self.assertEqual(len(lots_bloques(direction)), 2)


class EnvoiDesAlertes(TestCase):
    def setUp(self):
        self.site, self.emplacement, self.taxon, self.accession = jeu_minimal()
        self.curateur = Utilisateur.objects.create_user(
            username="curateur", password="motdepasse-long-2026", role=Role.CURATEUR,
            email="curateur@fofifa.mg")
        Lot.objects.create(accession=self.accession, code="L-FAIBLE",
                           emplacement=self.emplacement, quantite=Decimal("500"),
                           unite=Lot.Unite.GRAINES, dernier_taux=40,
                           date_dernier_test=timezone.localdate())

    def test_un_courriel_part_avec_le_detail(self):
        envoyer_alertes()
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("L-FAIBLE", mail.outbox[0].body)
        self.assertIn("1 point(s)", mail.outbox[0].subject)

    def test_rien_a_signaler_rien_envoye(self):
        """Une alerte qui arrive pour rien finit par n'être plus lue du tout."""
        Lot.objects.all().update(dernier_taux=95, date_dernier_test=timezone.localdate())
        mail.outbox.clear()
        envoyer_alertes()
        self.assertEqual(mail.outbox, [])

    def test_la_simulation_n_envoie_rien(self):
        mail.outbox.clear()
        rapport = envoyer_alertes(simulation=True)
        self.assertEqual(mail.outbox, [])
        self.assertTrue(any(total for _, total, _ in rapport))
