"""Vente au poids, déclaration de paiement et vérification par l'agent."""
from decimal import Decimal

from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework.test import APITestCase

from apps.conservation.models import Accession, Lot
from apps.core.models import Role, Utilisateur
from apps.referentiels.models import Emplacement, Site, Taxon
from apps.ventes.models import (Client, Commande, LigneCommande, NumeroPaiement,
                                Paiement, Produit)


def image_minimale():
    """Un PNG 1×1 valide : Pillow doit pouvoir l'ouvrir."""
    octets = (b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
              b"\x08\x06\x00\x00\x00\x1f\x15\xc4\x89\x00\x00\x00\nIDATx\x9cc\x00"
              b"\x01\x00\x00\x05\x00\x01\r\n-\xb4\x00\x00\x00\x00IEND\xaeB`\x82")
    return SimpleUploadedFile("preuve.png", octets, content_type="image/png")


class Base(APITestCase):
    def setUp(self):
        cache.clear()
        self.site = Site.objects.create(code="ANT", nom="Station d'Antsirabe",
                                        region="Vakinankaratra", point_de_retrait=True)
        emplacement = Emplacement.objects.create(site=self.site, code="MAG")
        taxon = Taxon.objects.create(genre="Oryza", espece="sativa", nom_commun="Riz",
                                     seuil_germination=75)
        self.accession = Accession.objects.create(
            numero="RIZ-00001", taxon=taxon, site_detenteur=self.site,
            nom_accession="Vary lava mena", cycle_jours=135,
            dose_par_hectare=Decimal("60"), altitude_min_m=1200, altitude_max_m=1800,
            atouts="Grain long", tolerances="Tolère le froid")
        self.lot = Lot.objects.create(accession=self.accession, code="C-01",
                                      emplacement=emplacement, usage=Lot.Usage.COMMERCIAL,
                                      quantite=Decimal("200"), unite=Lot.Unite.KG,
                                      dernier_taux=94)
        self.produit = Produit.objects.create(
            nom="Semence de riz — Vary lava mena", accession=self.accession, lot=self.lot,
            conditionnement="sac de 5 kg", quantite_par_unite=Decimal("5"),
            prix=Decimal("4500"), site_retrait=self.site, publie=True,
            vente_au_poids=True, prix_par_kg=Decimal("1100"),
            quantite_min_g=100, pas_g=50)
        self.client_boutique = Client.objects.create(nom="Rakoto Jean",
                                                     telephone="034 12 345 67")
        self.agent = Utilisateur.objects.create_user(
            username="commercial", password="x", role=Role.COMMERCIAL)

    def commande_simple(self, sacs=2):
        commande = Commande.objects.create(client=self.client_boutique,
                                           mode_retrait=Commande.Retrait.STATION,
                                           site_retrait=self.site)
        LigneCommande.objects.create(commande=commande, produit=self.produit,
                                     quantite=sacs)
        return commande


class VenteAuPoids(Base):
    def test_le_prix_au_kilo_prime_sur_le_prix_du_sac(self):
        """Peser et ensacher coûte : le tarif du vrac se saisit à part."""
        self.assertEqual(self.produit.prix_kilo, Decimal("1100"))

    def test_sans_tarif_propre_le_prix_du_sac_est_ramene_au_kilo(self):
        self.produit.prix_par_kg = None
        self.assertEqual(self.produit.prix_kilo, Decimal("900.00"))

    def test_une_ligne_au_poids_se_facture_au_gramme(self):
        commande = Commande.objects.create(client=self.client_boutique,
                                           site_retrait=self.site)
        ligne = LigneCommande.objects.create(commande=commande, produit=self.produit,
                                             au_poids=True, grammes=750)
        self.assertEqual(ligne.prix_unitaire, Decimal("1100"))
        self.assertEqual(ligne.montant, Decimal("825"))

    def test_une_ligne_au_poids_preleve_le_bon_poids_sur_le_lot(self):
        """Le lot est en kilos : 750 g doivent en sortir 0,75 et non 750."""
        commande = Commande.objects.create(client=self.client_boutique,
                                           site_retrait=self.site)
        ligne = LigneCommande.objects.create(commande=commande, produit=self.produit,
                                             au_poids=True, grammes=750)
        self.assertEqual(ligne.quantite_consommee, Decimal("0.75"))

    def test_un_meme_produit_peut_etre_commande_en_sacs_et_au_poids(self):
        commande = self.commande_simple(sacs=2)
        LigneCommande.objects.create(commande=commande, produit=self.produit,
                                     au_poids=True, grammes=500)
        self.assertEqual(commande.lignes.count(), 2)
        self.assertEqual(commande.sous_total, Decimal("9550"))

    def test_le_panier_refuse_un_poids_sous_le_minimum(self):
        reponse = self.client.post("/api/boutique/commander/", {
            "nom": "Rakoto", "telephone": "034 12 345 67",
            "mode_retrait": "STATION", "site_retrait": self.site.pk,
            "mode_paiement": "MVOLA",
            "lignes": [{"produit": self.produit.pk, "au_poids": True, "grammes": 50}],
        }, format="json")
        self.assertEqual(reponse.status_code, 400)
        self.assertIn("100 g", str(reponse.data))

    def test_le_panier_refuse_un_poids_hors_du_pas_de_pesee(self):
        reponse = self.client.post("/api/boutique/commander/", {
            "nom": "Rakoto", "telephone": "034 12 345 67",
            "mode_retrait": "STATION", "site_retrait": self.site.pk,
            "mode_paiement": "MVOLA",
            "lignes": [{"produit": self.produit.pk, "au_poids": True, "grammes": 175}],
        }, format="json")
        self.assertEqual(reponse.status_code, 400)
        self.assertIn("multiple de 50", str(reponse.data))

    def test_un_visiteur_commande_une_quantite_pesee(self):
        reponse = self.client.post("/api/boutique/commander/", {
            "nom": "Rakoto", "telephone": "034 12 345 67",
            "mode_retrait": "STATION", "site_retrait": self.site.pk,
            "mode_paiement": "MVOLA",
            "lignes": [{"produit": self.produit.pk, "au_poids": True, "grammes": 750}],
        }, format="json")
        self.assertEqual(reponse.status_code, 201)
        commande = Commande.objects.get(numero=reponse.data["numero"])
        self.assertEqual(commande.sous_total, Decimal("825"))

    def test_la_preparation_sort_le_poids_exact_du_lot(self):
        commande = Commande.objects.create(client=self.client_boutique,
                                           site_retrait=self.site,
                                           statut=Commande.Statut.PAYEE)
        LigneCommande.objects.create(commande=commande, produit=self.produit,
                                     au_poids=True, grammes=2500)
        commande.preparer(utilisateur=self.agent)
        self.lot.refresh_from_db()
        self.assertEqual(self.lot.quantite, Decimal("197.50"))

    def test_la_boutique_publie_le_prix_au_kilo_mais_pas_le_stock(self):
        fiche = self.client.get("/api/boutique/").data["results"][0]
        self.assertEqual(fiche["prix_kilo"], "1100.00")
        self.assertTrue(fiche["vente_au_poids"])
        self.assertNotIn("stock_disponible", fiche)


class FiltresBoutique(Base):
    def test_le_filtre_altitude_garde_les_varietes_adaptees(self):
        self.assertEqual(self.client.get("/api/boutique/?altitude=1400").data["count"], 1)

    def test_le_filtre_altitude_ecarte_les_autres(self):
        self.assertEqual(self.client.get("/api/boutique/?altitude=300").data["count"], 0)

    def test_le_filtre_cycle_ecarte_les_varietes_trop_longues(self):
        self.assertEqual(self.client.get("/api/boutique/?cycle_max=110").data["count"], 0)

    def test_le_critere_cherche_dans_les_atouts_et_tolerances(self):
        self.assertEqual(self.client.get("/api/boutique/?critere=froid").data["count"], 1)

    def test_la_carte_porte_les_pastilles_de_decision(self):
        fiche = self.client.get("/api/boutique/").data["results"][0]
        self.assertEqual(fiche["resume"], ["135 jours", "1200–1800 m", "Grain long"])


class DeclarationDuPaiement(Base):
    def setUp(self):
        super().setUp()
        NumeroPaiement.objects.create(mode=Paiement.Mode.MVOLA, numero="034 00 000 00",
                                      titulaire="FOFIFA — Banque de gènes", ordre=1)
        self.commande = self.commande_simple()
        Paiement.objects.create(commande=self.commande, mode=Paiement.Mode.MVOLA,
                                montant=self.commande.total,
                                statut=Paiement.Statut.ATTENTE)

    def declarer(self, **extra):
        donnees = {"numero": self.commande.numero, "telephone": "034 12 345 67",
                   "mode": "MVOLA", "reference": "MV-2026-0041"}
        donnees.update(extra)
        return self.client.post("/api/boutique/declarer-paiement/", donnees)

    def test_les_numeros_sont_publics(self):
        reponse = self.client.get("/api/boutique/numeros-paiement/")
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(reponse.data[0]["numero"], "034 00 000 00")

    def test_un_numero_inactif_n_est_pas_propose(self):
        NumeroPaiement.objects.update(actif=False)
        self.assertEqual(self.client.get("/api/boutique/numeros-paiement/").data, [])

    def test_le_client_declare_avec_une_reference(self):
        reponse = self.declarer()
        self.assertEqual(reponse.status_code, 201)
        paiement = self.commande.paiements.get()
        self.assertTrue(paiement.declare_par_client)
        self.assertEqual(paiement.reference, "MV-2026-0041")

    def test_la_declaration_ne_fait_pas_avancer_la_commande(self):
        """Tant qu'un agent n'a rien vérifié, la commande reste en attente."""
        self.declarer()
        self.commande.refresh_from_db()
        self.assertEqual(self.commande.statut, Commande.Statut.ATTENTE_PAIEMENT)

    def test_le_client_declare_avec_une_capture_seule(self):
        reponse = self.declarer(reference="", capture=image_minimale())
        self.assertEqual(reponse.status_code, 201)
        self.assertTrue(self.commande.paiements.get().capture)

    def test_sans_reference_ni_capture_la_declaration_est_refusee(self):
        reponse = self.declarer(reference="")
        self.assertEqual(reponse.status_code, 400)
        self.assertIn("référence", str(reponse.data))

    def test_on_ne_declare_pas_sur_la_commande_d_un_autre(self):
        """Le numéro seul ne suffit pas : il faut le téléphone du client."""
        reponse = self.declarer(telephone="034 99 999 99")
        self.assertEqual(reponse.status_code, 400)
        self.assertIn("Aucune commande", str(reponse.data))

    def test_une_seconde_declaration_est_refusee(self):
        self.declarer()
        reponse = self.declarer(reference="MV-2026-0042")
        self.assertEqual(reponse.status_code, 400)
        self.assertIn("déjà en cours", str(reponse.data))

    def test_on_ne_declare_pas_sur_une_commande_annulee(self):
        self.commande.marquer(Commande.Statut.ANNULEE)
        reponse = self.declarer()
        self.assertEqual(reponse.status_code, 400)
        self.assertIn("annulée", str(reponse.data))

    def test_la_declaration_complete_le_paiement_existant(self):
        """La commande en crée un en attente : on le remplit, on n'en empile
        pas un second pour le même encaissement."""
        self.declarer()
        self.assertEqual(self.commande.paiements.count(), 1)


class VerificationParLAgent(Base):
    def setUp(self):
        super().setUp()
        self.commande = self.commande_simple()
        self.paiement = Paiement.objects.create(
            commande=self.commande, mode=Paiement.Mode.MVOLA,
            montant=self.commande.total, reference="MV-2026-0041",
            statut=Paiement.Statut.ATTENTE, declare_par_client=True)
        self.client.force_authenticate(self.agent)

    def test_la_file_ne_montre_que_les_declarations_a_verifier(self):
        Paiement.objects.create(commande=self.commande_simple(),
                                mode=Paiement.Mode.MVOLA, montant=Decimal("9000"),
                                statut=Paiement.Statut.CONFIRME, declare_par_client=True)
        reponse = self.client.get("/api/paiements/?a_verifier=1")
        self.assertEqual(reponse.data["count"], 1)

    def test_la_file_porte_le_montant_attendu_et_l_ecart(self):
        self.paiement.montant = Decimal("8000")
        self.paiement.save()
        fiche = self.client.get(f"/api/paiements/{self.paiement.pk}/").data
        self.assertEqual(fiche["montant_attendu"], "9000.00")
        self.assertEqual(Decimal(fiche["ecart"]), Decimal("-1000"))

    def test_valider_passe_la_commande_en_payee(self):
        reponse = self.client.post(f"/api/paiements/{self.paiement.pk}/valider/")
        self.assertEqual(reponse.status_code, 200)
        self.commande.refresh_from_db()
        self.assertEqual(self.commande.statut, Commande.Statut.PAYEE)

    def test_valider_garde_qui_a_verifie_et_quand(self):
        self.client.post(f"/api/paiements/{self.paiement.pk}/valider/")
        self.paiement.refresh_from_db()
        self.assertEqual(self.paiement.verifie_par, self.agent)
        self.assertIsNotNone(self.paiement.date_verification)

    def test_refuser_sans_motif_est_impossible(self):
        reponse = self.client.post(f"/api/paiements/{self.paiement.pk}/refuser/",
                                   {"motif": "  "}, format="json")
        self.assertEqual(reponse.status_code, 400)

    def test_refuser_annule_la_commande(self):
        reponse = self.client.post(f"/api/paiements/{self.paiement.pk}/refuser/",
                                   {"motif": "Transfert introuvable"}, format="json")
        self.assertEqual(reponse.status_code, 200)
        self.commande.refresh_from_db()
        self.assertEqual(self.commande.statut, Commande.Statut.ANNULEE)

    def test_demander_une_correction_laisse_la_commande_au_client(self):
        """Une référence mal recopiée ne doit pas tout faire recommencer."""
        self.client.post(f"/api/paiements/{self.paiement.pk}/refuser/",
                         {"motif": "Référence illisible", "annuler_commande": False},
                         format="json")
        self.commande.refresh_from_db()
        self.paiement.refresh_from_db()
        self.assertEqual(self.commande.statut, Commande.Statut.ATTENTE_PAIEMENT)
        self.assertEqual(self.paiement.statut, Paiement.Statut.A_CORRIGER)

    def test_un_paiement_confirme_ne_se_refuse_plus(self):
        self.paiement.valider(utilisateur=self.agent)
        reponse = self.client.post(f"/api/paiements/{self.paiement.pk}/refuser/",
                                   {"motif": "Erreur"}, format="json")
        self.assertEqual(reponse.status_code, 400)

    def test_un_technicien_ne_valide_pas_un_paiement(self):
        technicien = Utilisateur.objects.create_user(username="tech", password="x",
                                                     role=Role.TECHNICIEN)
        self.client.force_authenticate(technicien)
        reponse = self.client.post(f"/api/paiements/{self.paiement.pk}/valider/")
        self.assertEqual(reponse.status_code, 403)

    def test_la_decision_est_inscrite_au_journal(self):
        from apps.core.models import JournalAudit
        self.client.post(f"/api/paiements/{self.paiement.pk}/valider/")
        trace = JournalAudit.objects.filter(modele="Paiement").last()
        self.assertEqual(trace.utilisateur, self.agent)
        self.assertIn(self.commande.numero, trace.libelle)

    def test_le_stock_ne_bouge_pas_avant_la_validation(self):
        quantite = self.lot.quantite
        self.lot.refresh_from_db()
        self.assertEqual(self.lot.quantite, quantite)


class CatalogueVersCommande(Base):
    """Le catalogue scientifique mène à la commande, sans rien révéler de la
    collecte."""

    def setUp(self):
        super().setUp()
        self.accession.visible_catalogue = True
        self.accession.lieu_collecte = "Ambositra, bas-fond de Mahazoarivo"
        self.accession.latitude = Decimal("-20.53100")
        self.accession.longitude = Decimal("47.24700")
        self.accession.save()

    def fiche(self):
        return self.client.get(f"/api/catalogue/{self.accession.numero}/").data

    def test_la_fiche_est_publique(self):
        reponse = self.client.get(f"/api/catalogue/{self.accession.numero}/")
        self.assertEqual(reponse.status_code, 200)

    def test_la_fiche_porte_les_produits_en_vente(self):
        produits = self.fiche()["produits"]
        self.assertEqual(len(produits), 1)
        self.assertEqual(produits[0]["id"], self.produit.pk)
        self.assertEqual(produits[0]["prix_kilo"], "1100.00")

    def test_un_produit_non_publie_n_apparait_pas(self):
        self.produit.publie = False
        self.produit.save()
        self.assertEqual(self.fiche()["produits"], [])

    def test_le_lieu_de_collecte_et_le_gps_restent_confidentiels(self):
        """La page annonce que la collecte n'est pas diffusée : l'API doit
        tenir cette promesse, fiche détaillée comprise."""
        fiche = self.fiche()
        for champ in ("lieu_collecte", "latitude", "longitude", "altitude",
                      "collecteur", "donneur", "numero_donneur"):
            self.assertNotIn(champ, fiche)

    def test_le_lot_et_les_quantites_restent_hors_du_catalogue(self):
        produit = self.fiche()["produits"][0]
        for champ in ("lot", "stock_disponible", "quantite_par_unite"):
            self.assertNotIn(champ, produit)

    def test_la_fiche_porte_la_dose_et_les_bornes_d_altitude(self):
        fiche = self.fiche()
        self.assertEqual(fiche["dose_par_hectare"], "60.00")
        self.assertEqual(fiche["altitude_min_m"], 1200)

    def test_une_accession_non_publiee_reste_invisible(self):
        self.accession.visible_catalogue = False
        self.accession.save()
        reponse = self.client.get(f"/api/catalogue/{self.accession.numero}/")
        self.assertEqual(reponse.status_code, 404)


class PhotoDeLaBoutique(Base):
    """Une variété, une photo : le sac de 5 kg et le sac de 10 kg montrent la
    même plante sans qu'on ait à la verser deux fois."""

    def fiche(self):
        return self.client.get("/api/boutique/").data["results"][0]

    def test_sans_photo_nulle_part_la_boutique_n_en_invente_pas(self):
        fiche = self.fiche()
        self.assertIsNone(fiche["photo"])
        self.assertIsNone(fiche["photo_origine"])

    def test_la_photo_de_l_accession_sert_au_produit(self):
        self.accession.photo = image_minimale()
        self.accession.save()
        fiche = self.fiche()
        self.assertTrue(fiche["photo"])
        self.assertEqual(fiche["photo_origine"], "accession")

    def test_la_photo_du_produit_prime_sur_celle_de_l_accession(self):
        self.accession.photo = image_minimale()
        self.accession.save()
        self.produit.photo = image_minimale()
        self.produit.save()
        self.assertEqual(self.fiche()["photo_origine"], "produit")

    def test_l_url_de_la_photo_est_absolue(self):
        """Le site public et l'API ne sont pas forcément servis au même endroit."""
        self.accession.photo = image_minimale()
        self.accession.save()
        self.assertTrue(self.fiche()["photo"].startswith("http"))
