"""Cultures de rente : pas de multiplication, du commerce."""
from datetime import timedelta
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.utils import timezone
from rest_framework.test import APITestCase

from apps.conservation.models import Accession, Lot
from apps.core.models import Role, Utilisateur
from apps.referentiels.models import Emplacement, Filiere, Site, Taxon, TypeConservation
from apps.semences import plan as service_plan
from apps.semences import rente as service_rente
from apps.semences.models import BaremeMultiplication, PlanMultiplication
from apps.ventes.models import Client, Commande, LigneCommande, Paiement, Produit


def jeu_de_rente():
    """Une vanille et un cacao en magasin, prêts à vendre."""
    site = Site.objects.create(code="MDG-SAVA", nom="Station de Sambava",
                               region="Sava", point_de_retrait=True)
    magasin = Emplacement.objects.create(
        site=site, code="MAG", libelle="Magasin sec",
        type_conservation=TypeConservation.MAGASIN)
    produits = {}
    for genre, espece, nom, numero, stock, conditionnement, par_unite, prix in [
            ("Vanilla", "planifolia", "Vanille", "VAN-00001", Decimal("45"),
             "boîte de 1 kg", Decimal("1"), Decimal("260000")),
            ("Theobroma", "cacao", "Cacao", "CAC-00001", Decimal("1200"),
             "sac de 60 kg", Decimal("60"), Decimal("780000"))]:
        taxon = Taxon.objects.create(genre=genre, espece=espece, nom_commun=nom,
                                     filiere=Filiere.RENTE)
        accession = Accession.objects.create(numero=numero, taxon=taxon,
                                             nom_accession=f"{nom} de démonstration",
                                             site_detenteur=site)
        lot = Lot.objects.create(accession=accession, code=f"R-{numero}",
                                 emplacement=magasin, usage=Lot.Usage.COMMERCIAL,
                                 quantite=stock, unite=Lot.Unite.KG)
        produits[nom] = Produit.objects.create(
            nom=f"{nom} — lot marchand", categorie=Produit.Categorie.TRANSFORME,
            accession=accession, lot=lot, conditionnement=conditionnement,
            quantite_par_unite=par_unite, prix=prix, publie=True,
            site_retrait=site)
    return {"site": site, "magasin": magasin, "produits": produits}


class FiliereDuTaxon(APITestCase):
    """Deux chemins qui n'ont rien en commun."""

    def setUp(self):
        self.jeu = jeu_de_rente()
        self.vanille = self.jeu["produits"]["Vanille"].accession

    def test_la_filiere_vaut_semence_par_defaut(self):
        taxon = Taxon.objects.create(genre="Oryza", espece="sativa", nom_commun="Riz")
        self.assertEqual(taxon.filiere, Filiere.SEMENCE)

    def test_un_bareme_sur_une_culture_de_rente_est_refuse(self):
        """Un taux de multiplication pour la vanille n'aurait aucun sens."""
        bareme = BaremeMultiplication(
            accession=self.vanille, dose_semis_kg_ha=Decimal("60"),
            rendement_kg_ha=Decimal("1000"))
        with self.assertRaises(ValidationError) as contexte:
            bareme.full_clean()
        self.assertIn("culture de rente", str(contexte.exception))

    def test_l_apercu_refuse_et_renvoie_au_bon_ecran(self):
        resultat = service_plan.apercu(self.vanille, Decimal("1000"))
        self.assertFalse(resultat["possible"])
        self.assertIn("ni pré-base ni base", resultat["motif"])
        self.assertIn("Cultures de rente", resultat["motif"])

    def test_la_construction_d_un_plan_est_refusee(self):
        plan = PlanMultiplication.objects.create(
            accession=self.vanille, objectif_kg=Decimal("1000"), campagne="2028")
        with self.assertRaises(ValueError):
            service_plan.construire(plan, cycles=2)

    def test_le_catalogue_public_se_filtre_par_filiere(self):
        self.vanille.visible_catalogue = True
        self.vanille.save()
        reponse = self.client.get("/api/catalogue/?taxon__filiere=RENTE")
        self.assertEqual(reponse.status_code, 200)
        numeros = [ligne["numero"] for ligne in reponse.data["results"]]
        self.assertIn("VAN-00001", numeros)


class SuiviDesVentes(APITestCase):
    """Ce qui reste, ce qui part, ce qui est réellement rentré."""

    def setUp(self):
        self.jeu = jeu_de_rente()
        self.commercial = Utilisateur.objects.create_user(
            "vente", password="motdepasse-long", role=Role.COMMERCIAL)
        self.acheteur = Client.objects.create(
            nom="Sahanala Export", type=Client.Type.ENTREPRISE, region="Diana")

    def _vendre(self, produit, quantite, jours, payee=True):
        commande = Commande.objects.create(
            client=self.acheteur, site_retrait=self.jeu["site"],
            mode_retrait=Commande.Retrait.STATION)
        LigneCommande.objects.create(commande=commande, produit=produit,
                                     quantite=quantite)
        Commande.objects.filter(pk=commande.pk).update(
            cree_le=timezone.now() - timedelta(days=jours))
        if payee:
            commande.refresh_from_db()
            commande.enregistrer_paiement(Paiement.Mode.VIREMENT, commande.total,
                                          reference="VIR-1")
        return commande

    def test_le_suivi_separe_le_vendu_de_l_encaisse(self):
        """La distinction est le fond du suivi : une commande non payée peut
        encore échouer."""
        vanille = self.jeu["produits"]["Vanille"]
        self._vendre(vanille, 10, jours=20, payee=True)
        self._vendre(vanille, 5, jours=5, payee=False)
        resultat = service_rente.suivi(Filiere.RENTE)
        totaux = resultat["totaux"]
        self.assertEqual(Decimal(totaux["chiffre_affaires"]), Decimal("3900000"))
        self.assertEqual(Decimal(totaux["encaisse"]), Decimal("2600000"))
        self.assertEqual(Decimal(totaux["reste_a_encaisser"]), Decimal("1300000"))
        self.assertEqual(totaux["commandes"], 2)

    def test_une_commande_annulee_n_est_pas_une_vente(self):
        vanille = self.jeu["produits"]["Vanille"]
        commande = self._vendre(vanille, 10, jours=10, payee=False)
        commande.statut = Commande.Statut.ANNULEE
        commande.save(update_fields=["statut"])
        resultat = service_rente.suivi(Filiere.RENTE)
        self.assertEqual(Decimal(resultat["totaux"]["chiffre_affaires"]), Decimal("0"))
        self.assertEqual(resultat["transactions"], [])

    def test_la_periode_borne_le_calcul(self):
        vanille = self.jeu["produits"]["Vanille"]
        self._vendre(vanille, 10, jours=200, payee=True)   # hors des 90 jours
        self._vendre(vanille, 2, jours=10, payee=True)
        resultat = service_rente.suivi(Filiere.RENTE)
        self.assertEqual(Decimal(resultat["totaux"]["chiffre_affaires"]),
                         Decimal("520000"))
        hier = timezone.localdate() - timedelta(days=1)
        large = service_rente.suivi(Filiere.RENTE,
                                    depuis=hier - timedelta(days=365))
        self.assertEqual(Decimal(large["totaux"]["chiffre_affaires"]),
                         Decimal("3120000"))

    def test_chaque_produit_porte_son_stock_et_ses_ventes(self):
        self._vendre(self.jeu["produits"]["Cacao"], 2, jours=15, payee=True)
        resultat = service_rente.suivi(Filiere.RENTE)
        par_nom = {ligne["nom"]: ligne for ligne in resultat["produits"]}
        cacao = par_nom["Cacao — lot marchand"]
        # 2 sacs de 60 kg prélevés sur 1 200 kg : le stock a bougé à la
        # préparation seulement, mais la quantité vendue se lit tout de suite.
        self.assertEqual(Decimal(cacao["quantite_vendue"]), Decimal("120"))
        self.assertEqual(Decimal(cacao["chiffre_affaires"]), Decimal("1560000"))
        self.assertEqual(cacao["commandes"], 1)
        self.assertIsNotNone(cacao["derniere_vente"])
        vanille = par_nom["Vanille — lot marchand"]
        self.assertEqual(Decimal(vanille["quantite_vendue"]), Decimal("0"))
        self.assertEqual(vanille["unites_vendables"], 45)

    def test_les_semences_ne_se_melangent_pas_a_la_rente(self):
        taxon = Taxon.objects.create(genre="Oryza", espece="sativa", nom_commun="Riz")
        accession = Accession.objects.create(numero="RIZ-00001", taxon=taxon,
                                             site_detenteur=self.jeu["site"])
        lot = Lot.objects.create(accession=accession, code="RZ-1",
                                 emplacement=self.jeu["magasin"],
                                 usage=Lot.Usage.COMMERCIAL,
                                 quantite=Decimal("500"), unite=Lot.Unite.KG)
        riz = Produit.objects.create(
            nom="Semence de riz", accession=accession, lot=lot,
            conditionnement="sac de 5 kg", quantite_par_unite=Decimal("5"),
            prix=Decimal("4500"), publie=True)
        self._vendre(riz, 3, jours=10, payee=True)
        rente = service_rente.suivi(Filiere.RENTE)
        self.assertEqual(Decimal(rente["totaux"]["chiffre_affaires"]), Decimal("0"))
        semence = service_rente.suivi(Filiere.SEMENCE)
        self.assertEqual(Decimal(semence["totaux"]["chiffre_affaires"]),
                         Decimal("13500"))

    def test_la_transaction_dit_la_commande_et_le_paiement(self):
        self._vendre(self.jeu["produits"]["Vanille"], 4, jours=3, payee=False)
        resultat = service_rente.suivi(Filiere.RENTE)
        ligne = resultat["transactions"][0]
        self.assertEqual(ligne["statut_code"], Commande.Statut.ATTENTE_PAIEMENT)
        self.assertEqual(ligne["paiement"], "Aucun")
        self.assertEqual(ligne["conditionnement"], "boîte de 1 kg")
        self.assertEqual(Decimal(ligne["quantite_consommee"]), Decimal("4"))


class ApiDeLaRente(APITestCase):
    def setUp(self):
        self.jeu = jeu_de_rente()
        self.commercial = Utilisateur.objects.create_user(
            "vente", password="motdepasse-long", role=Role.COMMERCIAL)
        self.technicien = Utilisateur.objects.create_user(
            "tech", password="motdepasse-long", role=Role.TECHNICIEN)

    def test_le_suivi_est_servi_par_l_api(self):
        self.client.force_authenticate(self.commercial)
        reponse = self.client.get("/api/suivi-ventes/?filiere=RENTE")
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(len(reponse.data["produits"]), 2)
        self.assertIn("totaux", reponse.data)

    def test_une_filiere_inconnue_est_refusee(self):
        self.client.force_authenticate(self.commercial)
        reponse = self.client.get("/api/suivi-ventes/?filiere=CAFEINE")
        self.assertEqual(reponse.status_code, 400)

    def test_une_periode_a_l_envers_est_refusee(self):
        self.client.force_authenticate(self.commercial)
        reponse = self.client.get(
            "/api/suivi-ventes/?depuis=2026-12-01&jusqu_a=2026-11-01")
        self.assertEqual(reponse.status_code, 400)

    def test_une_date_mal_formee_est_refusee(self):
        self.client.force_authenticate(self.commercial)
        reponse = self.client.get("/api/suivi-ventes/?depuis=01/12/2026")
        self.assertEqual(reponse.status_code, 400)

    def test_le_commercial_publie_et_retire(self):
        produit = self.jeu["produits"]["Cacao"]
        self.client.force_authenticate(self.commercial)
        reponse = self.client.post(f"/api/produits/{produit.pk}/publication/",
                                   {"publie": False}, format="json")
        self.assertEqual(reponse.status_code, 200)
        produit.refresh_from_db()
        self.assertFalse(produit.publie)
        self.client.post(f"/api/produits/{produit.pk}/publication/",
                         {"publie": True}, format="json")
        produit.refresh_from_db()
        self.assertTrue(produit.publie)

    def test_le_technicien_ne_publie_pas(self):
        produit = self.jeu["produits"]["Cacao"]
        self.client.force_authenticate(self.technicien)
        reponse = self.client.post(f"/api/produits/{produit.pk}/publication/",
                                   {"publie": False}, format="json")
        self.assertEqual(reponse.status_code, 403)

    def test_publier_sans_lot_est_refuse(self):
        """La règle existante tient : on ne publie pas ce qu'on n'a pas."""
        produit = self.jeu["produits"]["Cacao"]
        produit.publie = False
        produit.lot = None
        produit.save()
        self.client.force_authenticate(self.commercial)
        reponse = self.client.post(f"/api/produits/{produit.pk}/publication/",
                                   {"publie": True}, format="json")
        self.assertEqual(reponse.status_code, 400)

    def test_le_commercial_peut_simuler_sans_pouvoir_enregistrer(self):
        """Une simulation n'écrit rien : la refuser à qui reçoit la commande
        n'avait pas de sens."""
        taxon = Taxon.objects.create(genre="Oryza", espece="sativa", nom_commun="Riz")
        accession = Accession.objects.create(numero="RIZ-00002", taxon=taxon,
                                             site_detenteur=self.jeu["site"])
        BaremeMultiplication.objects.create(
            accession=accession, dose_semis_kg_ha=Decimal("60"),
            rendement_kg_ha=Decimal("1000"), taux_perte_pourcent=Decimal("16"))
        self.client.force_authenticate(self.commercial)
        apercu = self.client.post("/api/plans/apercu/", {
            "accession": accession.pk, "objectif_kg": "10000", "cycles": 2},
            format="json")
        self.assertEqual(apercu.status_code, 200)
        self.assertTrue(apercu.data["possible"])
        # Mais il ne crée pas de plan.
        creation = self.client.post("/api/plans/", {
            "accession": accession.pk, "objectif_kg": "1000", "campagne": "2028"},
            format="json")
        self.assertEqual(creation.status_code, 403)
