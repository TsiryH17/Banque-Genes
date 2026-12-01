"""Tests des demandes de germoplasme et du régime d'accord applicable."""
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.test import TestCase
from rest_framework.test import APITestCase

from apps.conservation.models import Accession, Lot, Mouvement
from apps.core.models import Domaine, Role, Utilisateur
from apps.distribution.models import Demande, LigneDemande
from apps.referentiels.models import Emplacement, Site, Taxon


def accession_avec_lot(numero, *, smta=True, disponible=True, quantite="500", taux=90,
                       site=None, emplacement=None, taxon=None):
    site = site or Site.objects.create(code=f"S{numero[-3:]}", nom=f"Station {numero}")
    emplacement = emplacement or Emplacement.objects.create(site=site, code=f"E{numero[-3:]}")
    taxon = taxon or Taxon.objects.create(genre="Oryza", espece=numero.lower(),
                                          nom_commun="Riz", seuil_germination=75)
    accession = Accession.objects.create(
        numero=numero, taxon=taxon, site_detenteur=site, domaine=Domaine.VEGETAL,
        sous_smta=smta, disponible_distribution=disponible)
    lot = Lot.objects.create(accession=accession, code=f"L-{numero}",
                             emplacement=emplacement, quantite=Decimal(quantite),
                             unite=Lot.Unite.G, dernier_taux=taux)
    return accession, lot, site, emplacement, taxon


def demande_pour(accession, lot, **options):
    valeurs = {"nom_demandeur": "Dr Rakoto", "institution": "Université d'Antananarivo",
               "courriel": "rakoto@univ.mg", "objet": "Essai variétal"}
    valeurs.update(options)
    demande = Demande.objects.create(**valeurs)
    LigneDemande.objects.create(demande=demande, accession=accession, lot=lot,
                                quantite_demandee=Decimal("50"), unite=Lot.Unite.G)
    return demande


class RegimeDAccord(TestCase):
    def test_une_culture_du_traite_releve_du_smta(self):
        accession, lot, *_ = accession_avec_lot("RIZ-001", smta=True)
        demande = demande_pour(accession, lot)
        self.assertEqual(demande.accord_requis(), Demande.Accord.SMTA)

    def test_hors_traite_et_en_interne_le_transfert_est_interne(self):
        accession, lot, *_ = accession_avec_lot("FOR-001", smta=False)
        demande = demande_pour(accession, lot)
        self.assertEqual(demande.accord_requis(), Demande.Accord.INTERNE)

    def test_hors_traite_avec_usage_commercial_releve_de_l_apa(self):
        accession, lot, *_ = accession_avec_lot("FOR-002", smta=False)
        demande = demande_pour(accession, lot, usage_commercial=True)
        self.assertEqual(demande.accord_requis(), Demande.Accord.APA)

    def test_une_demande_etrangere_sur_du_hors_traite_releve_de_l_apa(self):
        accession, lot, *_ = accession_avec_lot("FOR-003", smta=False)
        demande = demande_pour(accession, lot, pays="France")
        self.assertEqual(demande.accord_requis(), Demande.Accord.APA)


class ValidationDUneDemande(TestCase):
    def setUp(self):
        self.accession, self.lot, self.site, self.emplacement, self.taxon = \
            accession_avec_lot("RIZ-100")
        self.curateur = Utilisateur.objects.create_user(
            "curateur", password="motdepasse-long-2026", role=Role.CURATEUR)

    def test_la_reference_est_attribuee_automatiquement(self):
        demande = demande_pour(self.accession, self.lot)
        self.assertRegex(demande.reference, r"^DG-\d{4}-0001$")

    def test_accepter_sort_le_materiel_et_genere_l_accord(self):
        demande = demande_pour(self.accession, self.lot)
        demande.accepter(utilisateur=self.curateur)
        self.lot.refresh_from_db()
        self.assertEqual(self.lot.quantite, Decimal("450"))
        self.assertEqual(demande.statut, Demande.Statut.ACCEPTEE)
        self.assertEqual(demande.type_accord, Demande.Accord.SMTA)
        self.assertIn(demande.reference, demande.numero_accord)
        self.assertEqual(Mouvement.objects.filter(reference=demande.reference).count(), 1)

    def test_une_demande_sans_lot_choisi_est_refusee(self):
        demande = Demande.objects.create(nom_demandeur="X", courriel="x@y.mg", objet="Essai")
        LigneDemande.objects.create(demande=demande, accession=self.accession,
                                    quantite_demandee=Decimal("10"))
        with self.assertRaises(ValidationError):
            demande.accepter(utilisateur=self.curateur)

    def test_une_accession_non_diffusable_ne_se_sert_pas(self):
        self.accession.disponible_distribution = False
        self.accession.save()
        demande = demande_pour(self.accession, self.lot)
        with self.assertRaises(ValidationError):
            demande.accepter(utilisateur=self.curateur)
        self.lot.refresh_from_db()
        self.assertEqual(self.lot.quantite, Decimal("500"))

    def test_un_lot_bloque_fait_echouer_toute_la_demande(self):
        """Rien n'est servi à moitié : le premier lot reste intact."""
        autre, lot_bloque, *_ = accession_avec_lot(
            "RIZ-101", taux=60, site=self.site, emplacement=self.emplacement,
            taxon=self.taxon)
        demande = demande_pour(self.accession, self.lot)
        LigneDemande.objects.create(demande=demande, accession=autre, lot=lot_bloque,
                                    quantite_demandee=Decimal("10"), unite=Lot.Unite.G)
        with self.assertRaises(ValidationError):
            demande.accepter(utilisateur=self.curateur)
        self.lot.refresh_from_db()
        lot_bloque.refresh_from_db()
        self.assertEqual(self.lot.quantite, Decimal("500"))
        self.assertEqual(lot_bloque.quantite, Decimal("500"))
        self.assertEqual(Mouvement.objects.count(), 0)

    def test_une_demande_deja_acceptee_ne_se_sert_pas_deux_fois(self):
        demande = demande_pour(self.accession, self.lot)
        demande.accepter(utilisateur=self.curateur)
        with self.assertRaises(ValidationError):
            demande.accepter(utilisateur=self.curateur)
        self.lot.refresh_from_db()
        self.assertEqual(self.lot.quantite, Decimal("450"))

    def test_un_refus_doit_etre_motive(self):
        demande = demande_pour(self.accession, self.lot)
        with self.assertRaises(ValidationError):
            demande.refuser(utilisateur=self.curateur)
        demande.refuser(utilisateur=self.curateur, motif="Matériel en cours de régénération.")
        self.assertEqual(demande.statut, Demande.Statut.REFUSEE)

    def test_seule_une_demande_acceptee_s_expedie(self):
        demande = demande_pour(self.accession, self.lot)
        with self.assertRaises(ValidationError):
            demande.expedier(bordereau="BE-001")
        demande.accepter(utilisateur=self.curateur)
        demande.expedier(bordereau="BE-001")
        self.assertEqual(demande.statut, Demande.Statut.EXPEDIEE)

    def test_le_stock_commercial_ne_sert_pas_la_recherche(self):
        commercial = Lot.objects.create(accession=self.accession, code="C-01",
                                        emplacement=self.emplacement, quantite=100,
                                        usage=Lot.Usage.COMMERCIAL)
        ligne = LigneDemande(demande=demande_pour(self.accession, self.lot),
                             accession=self.accession, lot=commercial,
                             quantite_demandee=Decimal("10"))
        with self.assertRaises(ValidationError):
            ligne.clean()


class DroitsDemandeApi(APITestCase):
    def setUp(self):
        self.accession, self.lot, *_ = accession_avec_lot("RIZ-200")
        self.curateur = Utilisateur.objects.create_user(
            "curateur", password="motdepasse-long-2026", role=Role.CURATEUR)
        self.technicien = Utilisateur.objects.create_user(
            "technicien", password="motdepasse-long-2026", role=Role.TECHNICIEN)
        self.demande = demande_pour(self.accession, self.lot)

    def test_le_technicien_enregistre_une_demande(self):
        self.client.force_authenticate(self.technicien)
        reponse = self.client.post("/api/demandes/", {
            "nom_demandeur": "Dr Rasoa", "courriel": "rasoa@univ.mg",
            "objet": "Sélection", "lignes": [
                {"accession": self.accession.pk, "lot": self.lot.pk,
                 "quantite_demandee": "20", "unite": "G"}]}, format="json")
        self.assertEqual(reponse.status_code, 201)

    def test_le_technicien_ne_valide_pas(self):
        """La validation d'une sortie reste au curateur."""
        self.client.force_authenticate(self.technicien)
        reponse = self.client.post(f"/api/demandes/{self.demande.pk}/accepter/")
        self.assertEqual(reponse.status_code, 403)

    def test_le_curateur_valide(self):
        self.client.force_authenticate(self.curateur)
        reponse = self.client.post(f"/api/demandes/{self.demande.pk}/accepter/")
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(reponse.data["statut"], "ACCEPTEE")

    def test_le_motif_du_refus_remonte_en_erreur_lisible(self):
        self.client.force_authenticate(self.curateur)
        reponse = self.client.post(f"/api/demandes/{self.demande.pk}/refuser/")
        self.assertEqual(reponse.status_code, 400)
        self.assertIn("motivé", str(reponse.data))
