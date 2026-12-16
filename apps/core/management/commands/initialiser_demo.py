"""Jeu de démonstration : collection pilote riz, agents, chambre froide.

    python manage.py initialiser_demo

Crée des comptes dont le mot de passe est « fofifa2026demo ». À n'utiliser
qu'en développement.
"""
from decimal import Decimal
import datetime
import random

from django.core.exceptions import ValidationError
import os
from pathlib import Path

from django.conf import settings
from django.core.management import call_command
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from apps.conservation.models import (Accession, Lot, Mouvement, StatutBiologique,
                                       TestViabilite)
from apps.core.models import Domaine, Role, Utilisateur
from apps.distribution.models import Demande, LigneDemande
from apps.semences.models import (BaremeMultiplication, DemandeSemence, Incident,
                                   Parcelle, PlanMultiplication, ReleveTerrain)
from apps.semences import plan as service_plan
from apps.referentiels.models import (Descripteur, Emplacement, Filiere,
                                      NiveauAdministratif, Partenaire,
                                      Site, Taxon, Zone,
                                      TypeConservation)
from apps.ventes.models import (Client, Commande, LigneCommande, NumeroPaiement,
                                Paiement, Produit,
                                ZoneLivraison)

MOT_DE_PASSE = "fofifa2026demo"

VARIETES_RIZ = [
    ("Vary lava mena", "Vakinankaratra, Antsirabe II", -19.86541, 47.03322, 1520),
    ("Vary malady", "Alaotra-Mangoro, Ambatondrazaka", -17.83120, 48.41050, 780),
    ("Vary tsipala", "Itasy, Soavinandriana", -19.16200, 46.73500, 1240),
    ("Vary botry", "Boeny, Marovoay", -16.10200, 46.63800, 25),
    ("Vary mena gasy", "Amoron'i Mania, Ambositra", -20.53100, 47.24700, 1300),
    ("Vary rojo", "Haute Matsiatra, Fianarantsoa", -21.45200, 47.08600, 1100),
]

# Rubriques agronomiques de démonstration. Dans la vraie vie, ce sont les
# chercheurs qui les remplissent : ces valeurs sont là pour montrer la fiche.
FICHES_DEMO = {
    "Vary lava mena": dict(
        cycle_jours=135, rendement="3 à 4 t/ha en riziculture irriguée",
        dose_par_hectare=Decimal("60"), altitude_min_m=1200, altitude_max_m=1800,
        zones_adaptees="Hautes terres, 1 200 à 1 800 m",
        atouts="Grain long, bonne tenue à la cuisson, apprécié au marché",
        tolerances="Tolère le froid de début de cycle ; sensible à la verse en sol riche",
        conseils_culture="Pépinière de 25 à 30 jours. Repiquage en ligne à 20 × 20 cm, "
                         "deux brins par poquet. Première fumure au repiquage, seconde "
                         "au tallage. Récolte quand 80 % des grains sont jaunes."),
    "Vary malady": dict(
        cycle_jours=105, rendement="2,5 à 3,5 t/ha",
        dose_par_hectare=Decimal("80"), altitude_min_m=700, altitude_max_m=1000,
        zones_adaptees="Moyen Ouest et plaine de l'Alaotra, 700 à 1 000 m",
        atouts="Précoce : permet une deuxième culture dans la saison",
        tolerances="Supporte un déficit hydrique court en fin de cycle",
        conseils_culture="Semis direct possible en sol bien préparé. Densité de 60 à "
                         "80 kg/ha. Sarclage à 20 et 40 jours."),
    "Vary botry": dict(
        cycle_jours=120, rendement="3 t/ha en contre-saison",
        dose_par_hectare=Decimal("60"), altitude_min_m=0, altitude_max_m=400,
        zones_adaptees="Basse altitude, plaines de Marovoay et Ambato-Boeny",
        atouts="Adapté aux zones chaudes, bonne reprise après submersion",
        conseils_culture="Semis de contre-saison, avril à mai. Maîtrise de l'eau "
                         "indispensable au tallage."),
}


class Command(BaseCommand):
    help = "Crée un jeu de démonstration (collection pilote riz)."

    def add_arguments(self, analyseur):
        analyseur.add_argument("--accessions", type=int, default=24,
                               help="Nombre d'accessions à générer (24 par défaut).")

    @transaction.atomic
    def handle(self, *args, **options):
        aleatoire = random.Random(20261119)

        site, _ = Site.objects.get_or_create(
            code="MDG036",
            defaults={"nom": "Département de Recherches Rizicoles",
                      "region": "Analamanga", "commune": "Mahitsy",
                      "point_de_retrait": True})
        site_antsirabe, _ = Site.objects.get_or_create(
            code="SRR-ANT",
            defaults={"nom": "Station régionale d'Antsirabe", "region": "Vakinankaratra",
                      "commune": "Antsirabe", "point_de_retrait": True})

        chambre, _ = Emplacement.objects.get_or_create(
            site=site, code="CF1",
            defaults={"libelle": "Chambre froide 1",
                      "type_conservation": TypeConservation.CHAMBRE_FROIDE})
        etageres = {}
        for lettre in "ABCDEFGH":
            etagere, _ = Emplacement.objects.get_or_create(
                site=site, code=f"CF1-{lettre}",
                defaults={"parent": chambre, "libelle": f"Étagère {lettre}",
                          "type_conservation": TypeConservation.CHAMBRE_FROIDE})
            etageres[lettre] = etagere
        magasin, _ = Emplacement.objects.get_or_create(
            site=site_antsirabe, code="MAG-SEM",
            defaults={"libelle": "Magasin semences",
                      "type_conservation": TypeConservation.CHAMBRE_FROIDE})

        taxon, _ = Taxon.objects.get_or_create(
            genre="Oryza", espece="sativa", sous_taxon="",
            defaults={"nom_commun": "Riz", "nom_malgache": "Vary", "culture": "Riz",
                      "domaine": Domaine.VEGETAL, "seuil_germination": 75})

        collecteur, _ = Partenaire.objects.get_or_create(
            nom="Mission de prospection FOFIFA 2012",
            defaults={"type": Partenaire.Type.COLLECTEUR})

        for code, libelle, type_valeur, unite in [
            ("CYCLE", "Durée du cycle", Descripteur.TypeValeur.NOMBRE, "jours"),
            ("HAUT_PLANTE", "Hauteur de la plante", Descripteur.TypeValeur.NOMBRE, "cm"),
            ("COUL_GRAIN", "Couleur du grain", Descripteur.TypeValeur.LISTE, ""),
            ("RENDEMENT", "Rendement moyen", Descripteur.TypeValeur.NOMBRE, "t/ha"),
        ]:
            Descripteur.objects.get_or_create(
                code=code, defaults={"libelle": libelle, "domaine": Domaine.VEGETAL,
                                     "culture": "Riz", "type_valeur": type_valeur,
                                     "unite": unite})

        agents = [
            ("hery", "Hery", "Rabenja", Role.ADMIN, "Responsable informatique"),
            ("curateur.riz", "Aina", "Rakoto", Role.CURATEUR, "Curateur collection riz"),
            ("technicien1", "Fara", "Randria", Role.TECHNICIEN, "Technicienne de laboratoire"),
            ("commercial", "Tiana", "Rasoa", Role.COMMERCIAL, "Responsable des ventes"),
            ("direction", "Jean", "Andria", Role.DIRECTION, "Direction scientifique"),
        ]
        comptes = {}
        for identifiant, prenom, nom, role, fonction in agents:
            utilisateur, cree = Utilisateur.objects.get_or_create(
                username=identifiant,
                defaults={"first_name": prenom, "last_name": nom, "role": role,
                          "fonction": fonction,
                          "email": f"{identifiant}@fofifa.mg",
                          "is_staff": role in (Role.ADMIN, Role.DIRECTION),
                          "is_superuser": role == Role.ADMIN})
            if cree:
                utilisateur.set_password(MOT_DE_PASSE)
                utilisateur.save()
            # Le rattachement à des stations restreint ce qu'on voit. C'est
            # juste pour un curateur ou un technicien, affectés à une
            # collection ; ça ne l'est pas pour le commercial ni pour la
            # direction, dont le périmètre est national — sans quoi le
            # responsable des ventes ne verrait pas les cultures de rente des
            # stations côtières, qui sont pourtant son fonds de commerce.
            if role in (Role.CURATEUR, Role.TECHNICIEN):
                utilisateur.sites.add(site, site_antsirabe)
            comptes[role] = utilisateur

        curateur = comptes[Role.CURATEUR]
        nombre = options["accessions"]
        cree_accessions = 0

        for index in range(1, nombre + 1):
            nom, lieu, latitude, longitude, altitude = VARIETES_RIZ[index % len(VARIETES_RIZ)]
            numero = f"RIZ-{1260 + index:05d}"
            accession, nouveau = Accession.objects.get_or_create(
                numero=numero,
                defaults={
                    "domaine": Domaine.VEGETAL, "taxon": taxon,
                    "nom_accession": f"{nom} {index}" if index > len(VARIETES_RIZ) else nom,
                    "statut_biologique": StatutBiologique.LOCALE,
                    "site_detenteur": site, "curateur": curateur,
                    "lieu_collecte": lieu, "latitude": latitude, "longitude": longitude,
                    "altitude": altitude,
                    "date_acquisition": datetime.date(2012, 4, 18),
                    "collecteur": collecteur,
                    "type_conservation": TypeConservation.CHAMBRE_FROIDE,
                    "duplication_site": "Mahitsy · Svalbard",
                    "visible_catalogue": True, "disponible_distribution": True,
                    "sous_smta": True, "cree_par": curateur})
            if not nouveau:
                continue
            cree_accessions += 1

            lettre = "ABCDEFGH"[index % 8]
            lot_conservation = Lot.objects.create(
                accession=accession, code=f"L-2019-{index:02d}",
                emplacement=etageres[lettre], usage=Lot.Usage.CONSERVATION,
                quantite=aleatoire.randint(200, 900), unite=Lot.Unite.G,
                date_entree=datetime.date(2019, 7, 12), cree_par=curateur)

            # Historique de viabilité : la plupart des lots vieillissent doucement,
            # quelques-uns passent sous le seuil et doivent être régénérés.
            declin = aleatoire.choice([True, False, False])
            taux = [96, 92, 85, 78, 68] if declin else [95, 93, 90, 88, 86]
            for annee, valeur in zip([2014, 2017, 2020, 2023, 2026], taux):
                TestViabilite.objects.create(
                    lot=lot_conservation, date=datetime.date(annee, 3, 10),
                    taux_germination=valeur, nb_graines_testees=100,
                    operateur=comptes[Role.TECHNICIEN], methode="Papier filtre, 25 °C")

            Lot.objects.create(
                accession=accession, code=f"L-2024-{index:02d}",
                emplacement=etageres[lettre], usage=Lot.Usage.MULTIPLICATION,
                quantite=aleatoire.randint(1, 3), unite=Lot.Unite.KG,
                date_entree=datetime.date(2024, 6, 15), dernier_taux=91,
                date_dernier_test=datetime.date(2025, 6, 15), cree_par=curateur)

            if index % 3 == 0:
                lot_commercial = Lot.objects.create(
                    accession=accession, code=f"C-2025-{index:02d}",
                    emplacement=magasin, usage=Lot.Usage.COMMERCIAL,
                    quantite=aleatoire.randint(80, 300), unite=Lot.Unite.KG,
                    date_entree=datetime.date(2025, 9, 2), dernier_taux=88,
                    date_dernier_test=datetime.date(2025, 9, 2), cree_par=curateur)
                # Le lot vendu porte son propre test : c'est ce taux, et sa
                # date, que la boutique affiche à l'acheteur.
                TestViabilite.objects.create(
                    lot=lot_commercial, date=datetime.date(2026, 9, 12),
                    taux_germination=aleatoire.choice([88, 90, 91, 93, 94, 95]),
                    nb_graines_testees=200, operateur=comptes[Role.TECHNICIEN],
                    methode="Papier filtre, 25 °C")

        self._fiches_varietes()
        self._ventes(site_antsirabe, comptes)
        self._demandes(comptes)
        self._decoupage()
        self._semences(site_antsirabe, comptes, aleatoire)
        self._cultures_de_rente(site, comptes, aleatoire)

        bloques = sum(1 for lot in Lot.objects.select_related("accession__taxon")
                      if lot.bloque)
        rente = Accession.objects.filter(taxon__filiere=Filiere.RENTE).count()
        self.stdout.write(self.style.SUCCESS(
            f"{Accession.objects.count()} accessions "
            f"(dont {rente} en culture de rente) · {Lot.objects.count()} lots · "
            f"{bloques} lots sous le seuil"))
        self.stdout.write(
            f"{Produit.objects.count()} produits · {Commande.objects.count()} commandes · "
            f"{Demande.objects.count()} demandes de germoplasme · "
            f"{DemandeSemence.objects.count()} demandes de semence")
        self.stdout.write(f"Comptes de démonstration (mot de passe « {MOT_DE_PASSE} ») : "
                          + ", ".join(identifiant for identifiant, *_ in agents))

    def _fiches_varietes(self):
        """Remplit la conduite culturale des variétés connues du jeu d'essai."""
        for accession in Accession.objects.all():
            # Le jeu d'essai numérote les variétés (« Vary botry 15 ») :
            # on rattache la fiche au nom de base.
            nom = accession.nom_accession or ""
            fiche = next((f for base, f in FICHES_DEMO.items() if nom.startswith(base)), None)
            if not fiche:
                continue
            for champ, valeur in fiche.items():
                setattr(accession, champ, valeur)
            accession.save(update_fields=list(fiche) + ["modifie_le"])

    # -- Boutique -------------------------------------------------------------
    def _ventes(self, site_retrait, comptes):
        """Publie un produit par lot commercial, et passe une commande d'exemple."""
        
        commercial = comptes[Role.COMMERCIAL]
        prix = {0: 4500, 1: 5200, 2: 4800}
        for rang, lot in enumerate(Lot.objects.filter(usage=Lot.Usage.COMMERCIAL)
                                   .select_related("accession")[:6]):
            Produit.objects.get_or_create(
                nom=f"Semence de riz — {lot.accession.nom_accession}",
                conditionnement="sac de 5 kg",
                defaults={"categorie": Produit.Categorie.SEMENCE,
                          "domaine": Domaine.VEGETAL,
                          "description": "Semence certifiée, issue de la collection "
                                         "nationale de riz du FOFIFA.",
                          "accession": lot.accession, "lot": lot,
                          "quantite_par_unite": Decimal("5"),
                          "prix": Decimal(prix.get(rang % 3, 4500)),
                          # Le vrac est majoré : peser et ensacher coûte.
                          "vente_au_poids": True,
                          "prix_par_kg": Decimal(prix.get(rang % 3, 4500)) / 5
                                         * Decimal("1.2"),
                          "quantite_min_g": 100, "pas_g": 50,
                          "site_retrait": site_retrait,
                          "saison": "Septembre – novembre",
                          "publie": True, "cree_par": commercial})

        for mode, numero, ordre in [
            (Paiement.Mode.MVOLA, "034 00 000 00", 1),
            (Paiement.Mode.ORANGE, "032 00 000 00", 2),
            (Paiement.Mode.AIRTEL, "033 00 000 00", 3),
        ]:
            NumeroPaiement.objects.get_or_create(
                mode=mode, numero=numero,
                defaults={"titulaire": "FOFIFA — Semences", "ordre": ordre})

        for nom, regions, frais, delai in [
            ("Antananarivo et environs", ["Analamanga"], 8000, 2),
            ("Hautes terres", ["Vakinankaratra", "Itasy", "Bongolava"], 15000, 4),
            ("Côte Est", ["Atsinanana", "Analanjirofo", "Vatovavy"], 25000, 7),
            ("Autres régions", [], 35000, 10),
        ]:
            ZoneLivraison.objects.get_or_create(
                nom=nom, defaults={"regions": regions, "frais": Decimal(frais),
                                   "delai_jours": delai})

        client, _ = Client.objects.get_or_create(
            nom="Coopérative Tsiry", defaults={
                "type": Client.Type.COOPERATIVE, "telephone": "034 12 345 67",
                "region": "Vakinankaratra", "email": "tsiry@example.mg"})

        if not Commande.objects.exists():
            produits = list(Produit.objects.filter(publie=True)[:2])
            if produits:
                commande = Commande.objects.create(
                    client=client, site_retrait=site_retrait,
                    mode_retrait=Commande.Retrait.STATION, cree_par=commercial)
                for rang, produit in enumerate(produits):
                    LigneCommande.objects.create(commande=commande, produit=produit,
                                                 quantite=4 - rang)
                commande.enregistrer_paiement(
                    Paiement.Mode.MVOLA, commande.total, reference="MV-2026-0041",
                    utilisateur=commercial)

    # -- Demandes de germoplasme ----------------------------------------------
    def _demandes(self, comptes):
        from decimal import Decimal

        if Demande.objects.exists():
            return
        conservation = list(Lot.objects.filter(usage=Lot.Usage.CONSERVATION)
                            .select_related("accession__taxon"))
        servables = [lot for lot in conservation if not lot.bloque][:3]
        bloques = [lot for lot in conservation if lot.bloque][:1]
        if not servables:
            return

        # Une demande servable, pour voir le cycle complet jusqu'à l'accord.
        demande = Demande.objects.create(
            nom_demandeur="Dr Rakotondramanana", institution="Université d'Antananarivo",
            courriel="recherche@univ-antananarivo.mg",
            objet="Essai variétal sur les hautes terres, campagne 2026-2027.",
            cree_par=comptes[Role.TECHNICIEN])
        for lot in servables:
            LigneDemande.objects.create(
                demande=demande, accession=lot.accession, lot=lot,
                quantite_demandee=Decimal("50"), unite=Lot.Unite.G)

        # Une demande qui porte sur un lot sous le seuil : la validation la
        # refusera, ce qui montre la règle à l'œuvre.
        if bloques:
            seconde = Demande.objects.create(
                nom_demandeur="Mme Ranaivo", institution="FIFAMANOR",
                courriel="semences@fifamanor.mg",
                objet="Comparaison de variétés traditionnelles du Vakinankaratra.",
                cree_par=comptes[Role.TECHNICIEN])
            for lot in bloques + servables[:1]:
                LigneDemande.objects.create(
                    demande=seconde, accession=lot.accession, lot=lot,
                    quantite_demandee=Decimal("30"), unite=Lot.Unite.G)

    # -- Semences et multiplication -----------------------------------------
    def _semences(self, site, comptes, aleatoire):
        """Une campagne de multiplication en cours, avec ses accidents.

        Reconstitue ce qu'un responsable a sous les yeux en janvier : une
        grosse demande planifiée, des parcelles chez des producteurs, un
        relevé tombé à côté, et un cyclone qui met l'objectif en danger.
        """
        curateur = comptes[Role.CURATEUR]
        technicien = comptes[Role.TECHNICIEN]
        accessions = list(Accession.objects.order_by("numero")[:4])
        if not accessions:
            return

        # Barèmes : le riz d'abord, puis une valeur d'espèce par défaut.
        taxon = accessions[0].taxon
        BaremeMultiplication.objects.get_or_create(
            taxon=taxon, accession=None,
            defaults={"dose_semis_kg_ha": Decimal("60"),
                      "rendement_kg_ha": Decimal("1000"),
                      "taux_perte_pourcent": Decimal("16"),
                      "duree_cycle_jours": 120,
                      "remarques": "Valeur moyenne hautes terres, à affiner par variété.",
                      "cree_par": curateur})
        for accession, dose, rendement in zip(
                accessions, [Decimal("55"), Decimal("65"), Decimal("60")],
                [Decimal("1200"), Decimal("950"), Decimal("1100")]):
            BaremeMultiplication.objects.get_or_create(
                accession=accession,
                defaults={"dose_semis_kg_ha": dose, "rendement_kg_ha": rendement,
                          "taux_perte_pourcent": Decimal("15"),
                          "duree_cycle_jours": aleatoire.choice([115, 120, 130]),
                          "cree_par": curateur})

        # Multiplicateurs sous contrat.
        producteurs = []
        for nom, commune in [("Coopérative Soafaniry", "Ambohibary"),
                             ("Groupement Tsiroanomandidy Vao", "Tsiroanomandidy"),
                             ("M. Rakotoarisoa Jean", "Betafo")]:
            producteur, _ = Partenaire.objects.get_or_create(
                nom=nom, defaults={"type": Partenaire.Type.PRODUCTEUR,
                                   "contact": commune})
            producteurs.append(producteur)

        # Parcelles. L'une sans coordonnées, volontairement : c'est l'angle
        # mort que l'écran doit signaler.
        positions = [
            ("P-001", "Ambohibary bas-fond", Decimal("4.5"), -19.86590, 47.03330,
             "Ambohibary Centre"),
            ("P-002", "Betafo rive droite", Decimal("12.0"), -19.83500, 46.84500,
             "Betafo Ambany"),
            ("P-003", "Tsiroanomandidy plaine", Decimal("18.0"), -18.77000, 46.04000,
             "Tsiroanomandidy Plaine"),
        ]
        parcelles = []
        for code, nom, surface, latitude, longitude, fokontany in positions:
            # Le fokontany du découpage, pas du texte libre : c'est lui qui
            # remplit ensuite région, district et commune.
            #
            # Il se déduit des coordonnées, et non du nom : la démonstration
            # doit tenir aussi bien sur le découpage d'exemple que sur le
            # BD100 complet, où ces noms-là n'existent pas. Le nom ne sert
            # que de recours quand aucun contour ne renferme le point.
            zone = (Zone.contenant(latitude, longitude)
                    or Zone.objects.filter(
                        nom=fokontany,
                        niveau=NiveauAdministratif.FOKONTANY).first())
            parcelle, _ = Parcelle.objects.get_or_create(
                code=code,
                defaults={"nom": nom, "surface_ha": surface,
                          "latitude": Decimal(str(latitude)),
                          "longitude": Decimal(str(longitude)),
                          "zone": zone,
                          "multiplicateur": producteurs[len(parcelles) % 3],
                          "rayon_tolerance_m": 300, "cree_par": curateur})
            parcelles.append(parcelle)
        sans_position, _ = Parcelle.objects.get_or_create(
            code="P-004",
            defaults={"nom": "Mahitsy parcelle nord", "surface_ha": Decimal("6"),
                      # Sans coordonnées, le rattachement ne peut venir que
                      # du nom : c'est le cas « position non renseignée ».
                      "zone": (Zone.objects.filter(
                          nom="Mahitsy Avaratra",
                          niveau=NiveauAdministratif.FOKONTANY).first()
                          or Zone.contenant(-18.78, 47.21)),
                      "site": site, "multiplicateur": producteurs[0],
                      "cree_par": curateur})
        # Une parcelle dont les coordonnées contredisent la commune cochée :
        # c'est la faute de saisie que le contrôle de cohérence doit relever.
        Parcelle.objects.get_or_create(
            code="P-005",
            defaults={"nom": "Antsirabe essai variétal", "surface_ha": Decimal("1.2"),
                      # La zone des hautes terres, les coordonnées sur la
                      # côte est : 600 km d'écart, la contradiction saute aux
                      # yeux du contrôle sans dépendre d'un nom particulier.
                      "zone": (Zone.contenant(-19.86590, 47.03330)
                               or Zone.objects.filter(
                                   nom="Ambohibary Centre",
                                   niveau=NiveauAdministratif.FOKONTANY).first()),
                      "latitude": Decimal("-18.14900"),
                      "longitude": Decimal("49.40200"),
                      "site": site, "multiplicateur": producteurs[2],
                      "remarques": "Coordonnées à vérifier : saisies en bord de mer "
                                   "alors que la parcelle est déclarée sur les hauts "
                                   "plateaux.",
                      "cree_par": curateur})
        # Contour relevé au tour du champ sur la première : plus exigeant que
        # le rayon, et c'est lui qui tranche quand il existe.
        if not parcelles[0].contour:
            parcelles[0].contour = [[-19.8665, 47.0325], [-19.8665, 47.0341],
                                    [-19.8650, 47.0341], [-19.8650, 47.0325]]
            parcelles[0].save(update_fields=["contour", "modifie_le"])

        # Le calendrier se cale sur le jour où la démonstration est lancée :
        # une livraison dans neuf mois place le premier semis il y a
        # quelques semaines, et la campagne est donc réellement en cours.
        aujourdhui = timezone.localdate()
        livraison = aujourdhui + datetime.timedelta(days=280)
        campagne = str(livraison.year)
        if DemandeSemence.objects.filter(campagne=campagne).exists():
            return

        # La grosse demande : dix tonnes pour une campagne régionale.
        demande = DemandeSemence.objects.create(
            demandeur="Direction régionale du Vakinankaratra",
            organisme="Ministère de l'Agriculture et de l'Élevage",
            telephone="034 05 123 45", accession=accessions[0],
            quantite_kg=Decimal("10000"), campagne=campagne,
            date_livraison_souhaitee=livraison,
            priorite=DemandeSemence.Priorite.STRATEGIQUE, site=site,
            remarques="Programme de relance rizicole, 500 ha à emblaver.",
            cree_par=curateur, modifie_par=curateur)
        plan = PlanMultiplication.objects.create(
            demande=demande, accession=demande.accession,
            objectif_kg=demande.quantite_kg, campagne=campagne,
            date_livraison=demande.date_livraison_souhaitee,
            responsable=curateur, cree_par=curateur, modifie_par=curateur)
        service_plan.construire(plan, cycles=2)
        plan.statut = PlanMultiplication.Statut.EN_COURS
        plan.save(update_fields=["statut"])
        demande.statut = DemandeSemence.Statut.EN_COURS
        demande.save(update_fields=["statut"])

        etapes = list(plan.etapes.order_by("rang"))
        etapes[0].parcelle = parcelles[0]
        etapes[0].multiplicateur = producteurs[0]
        etapes[0].statut = etapes[0].Statut.EN_CULTURE
        etapes[0].date_semis_reelle = etapes[0].date_semis_prevue
        etapes[0].save()
        etapes[1].parcelle = parcelles[2]
        etapes[1].multiplicateur = producteurs[1]
        etapes[1].save()

        # Un relevé conforme, puis un relevé à six kilomètres : le cas
        # « cultivé ailleurs que sur la parcelle déclarée ».
        ReleveTerrain.objects.create(
            etape=etapes[0], parcelle=parcelles[0],
            date=timezone.now() - datetime.timedelta(days=20),
            latitude=Decimal("-19.86570"), longitude=Decimal("47.03350"),
            precision_m=9, stade=ReleveTerrain.Stade.LEVEE,
            etat_culture="bon", observations="Levée homogène, désherbage fait.",
            agent=technicien, cree_par=technicien)
        hors = ReleveTerrain.objects.create(
            etape=etapes[0], parcelle=parcelles[0],
            date=timezone.now() - datetime.timedelta(days=4),
            latitude=Decimal("-19.92000"), longitude=Decimal("47.03400"),
            precision_m=11, stade=ReleveTerrain.Stade.VEGETATIF,
            etat_culture="moyen",
            observations="Le producteur indique avoir semé sur un autre terrain.",
            agent=technicien, cree_par=technicien)
        # Des passages de routine, pour que le curseur de temps de la carte
        # ait un rythme à montrer. Le dessin voulu : P-001 suivie
        # régulièrement, P-002 abandonnée après deux visites, P-003 jamais
        # vue. C'est ce troisième cas qui doit sauter aux yeux — une parcelle
        # sans relevé ne produit aucune alerte tant qu'on ne la cherche pas.
        passages = [
            (parcelles[0], 90, "-19.86610", "47.03300", "levée",
             "Semis en place, densité correcte."),
            (parcelles[0], 70, "-19.86640", "47.03380", "végétatif",
             "Tallage en cours, parcelle propre."),
            (parcelles[0], 55, "-19.86600", "47.03360", "végétatif",
             "Apport d'urée réalisé."),
            (parcelles[1], 85, "-19.83530", "46.84470", "levée",
             "Pépinière repiquée la semaine passée."),
            (parcelles[1], 75, "-19.83480", "46.84540", "végétatif",
             "Rien à signaler."),
        ]
        for parcelle, recul, latitude, longitude, stade, note in passages:
            ReleveTerrain.objects.get_or_create(
                parcelle=parcelle,
                date=timezone.now() - datetime.timedelta(days=recul),
                defaults={
                    "etape": etapes[0] if parcelle == parcelles[0] else None,
                    "latitude": Decimal(latitude), "longitude": Decimal(longitude),
                    "precision_m": 8,
                    "stade": (ReleveTerrain.Stade.LEVEE if stade == "levée"
                              else ReleveTerrain.Stade.VEGETATIF),
                    "etat_culture": "bon", "observations": note,
                    "agent": technicien, "cree_par": technicien})

        if hors.hors_parcelle:
            Incident.objects.get_or_create(
                etape=etapes[0], parcelle=parcelles[0],
                type=Incident.Type.HORS_PARCELLE, date=hors.date.date(),
                defaults={"gravite": Incident.Gravite.GRAVE,
                          "perte_estimee_pourcent": Decimal("0"),
                          "description": (
                              f"Relevé à {hors.distance_parcelle_m} m de la "
                              "parcelle déclarée. Culture à localiser et à "
                              "régulariser au contrat."),
                          "latitude": hors.latitude, "longitude": hors.longitude,
                          "signale_par": technicien, "cree_par": technicien})

        # Le cyclone : il fait basculer la projection, des mois avant la livraison.
        Incident.objects.get_or_create(
            etape=etapes[0], parcelle=parcelles[0], type=Incident.Type.CYCLONE,
            date=aujourdhui - datetime.timedelta(days=9),
            defaults={"gravite": Incident.Gravite.CRITIQUE,
                      "perte_estimee_pourcent": Decimal("45"),
                      "description": ("Passage cyclonique, verse sur une grande "
                                      "partie de la parcelle. Récolte compromise."),
                      "signale_par": technicien, "cree_par": technicien})
        Incident.objects.get_or_create(
            etape=etapes[1], parcelle=parcelles[2],
            type=Incident.Type.MANQUE_INTRANTS,
            date=aujourdhui - datetime.timedelta(days=5),
            defaults={"gravite": Incident.Gravite.MOYENNE,
                      "perte_estimee_pourcent": Decimal("10"),
                      "description": ("Engrais non encore commandé pour ce rang. "
                                      "Sans fumure de fond, le rendement baissera "
                                      "d'environ un dixième."),
                      "statut": Incident.Statut.EN_TRAITEMENT,
                      "signale_par": technicien, "cree_par": technicien})

        # Deux demandes plus petites, encore à traiter.
        for nom, organisme, quantite, accession in [
                ("Coopérative Fanantenana", "Coopérative", Decimal("800"), accessions[1]),
                ("Commune rurale de Betafo", "Commune", Decimal("250"), accessions[2])]:
            DemandeSemence.objects.create(
                demandeur=nom, organisme=organisme, accession=accession,
                quantite_kg=quantite, campagne=campagne,
                date_livraison_souhaitee=livraison - datetime.timedelta(days=45),
                cree_par=curateur, modifie_par=curateur)

        # Une sortie non justifiée, telle qu'un ancien import a pu en laisser :
        # c'est ce que l'écran de traçabilité doit faire remonter.
        lot = Lot.objects.filter(usage=Lot.Usage.CONSERVATION).first()
        if lot:
            Mouvement.objects.create(
                lot=lot, type=Mouvement.Type.SORTIE, quantite=Decimal("15"),
                motif="Sortie", date=timezone.now() - datetime.timedelta(days=60))

    # -- Découpage administratif ----------------------------------------------
    def _decoupage(self):
        """Charge le découpage d'exemple livré avec le projet.

        Ce n'est pas le BD100 : ce sont des rectangles approchés, posés autour
        des parcelles de démonstration, pour que la carte ait un fond et que
        les contrôles de cohérence aient de quoi mordre. Le vrai jeu du FTM se
        charge ensuite par « importer_bd100 » ou, s'il vient de FOFIPATRIM,
        par « importer_bd100_fofipatrim » — l'un comme l'autre l'écrasent.
        Si un découpage est déjà en base, cette étape ne le touche pas.
        """
        if Zone.objects.exists():
            source = (Zone.objects.exclude(source__startswith="EXEMPLE")
                      .values_list("source", flat=True).first())
            self.stdout.write(
                f"{Zone.objects.count()} zones administratives déjà en base"
                + (f" ({source})" if source else " (jeu d'exemple)"))
            return
        dossier = Path(settings.BASE_DIR) / "docs" / "exemples" / "decoupage"
        couches = [("regions.geojson", NiveauAdministratif.REGION),
                   ("districts.geojson", NiveauAdministratif.DISTRICT),
                   ("communes.geojson", NiveauAdministratif.COMMUNE),
                   ("fokontanys.geojson", NiveauAdministratif.FOKONTANY)]
        for fichier, niveau in couches:
            chemin = dossier / fichier
            if not chemin.exists():
                continue
            with open(os.devnull, "w", encoding="utf-8") as silence:
                call_command("importer_bd100", str(chemin), niveau=niveau,
                             source="EXEMPLE — à remplacer par le BD100",
                             stdout=silence)
        self.stdout.write(
            f"{Zone.objects.count()} zones administratives (jeu d'exemple — "
            "chargez le BD100 du FTM avec « importer_bd100 »)")

    # -- Cultures de rente ----------------------------------------------------
    #
    # Dix espèces, seize lots marchands, un an de ventes. Un jeu plus petit
    # aurait montré que l'écran s'affiche ; celui-ci montre ce qu'il sert à
    # voir : un stock qui dort, un autre en rupture alors qu'il est publié,
    # des factures qui traînent, et des rythmes de vente très différents d'une
    # filière à l'autre.

    # Les régions productrices. La vanille ne pousse pas à Antananarivo, et un
    # point de retrait à six cents kilomètres de la récolte n'a pas de sens.
    STATIONS_DE_RENTE = [
        ("CRR-SAVA", "Centre régional de Sambava", "Sava", "Sambava"),
        ("CRR-ANJI", "Station de Fénérive-Est", "Analanjirofo", "Fénérive-Est"),
        ("CRR-DIANA", "Station d'Ambanja", "Diana", "Ambanja"),
        ("CRR-ATSI", "Station de Toamasina", "Atsinanana", "Toamasina"),
    ]

    # genre, espèce, nom commun, nom malgache, station, variétés
    # Chaque variété : nom, description, stock (kg), conditionnement,
    # quantité par unité, prix de l'unité, publié
    # Les quatre grandes cultures d'exportation malgaches, une variété
    # chacune. La vanille de la SAVA, le girofle d'Analanjirofo, le cacao du
    # Sambirano et l'arabica des hauts plateaux : ce sont celles que le FOFIFA
    # suit réellement, et chacune est rattachée à la station de sa région
    # productrice.
    #
    # genre, espèce, nom commun, nom malgache, station, variétés
    # Chaque variété : nom, description, stock (kg), conditionnement,
    # quantité par unité, prix de l'unité, publié
    ESPECES_DE_RENTE = [
        ("Vanilla", "planifolia", "Vanille", "Lavanila", "CRR-SAVA", [
            ("Vanille noire SAVA — gousses préparées",
             "Gousses noires de la région SAVA, 16 cm et plus, taux de "
             "vanilline contrôlé en laboratoire.",
             Decimal("145"), "boîte de 1 kg", Decimal("1"), Decimal("260000"), True),
        ]),
        ("Syzygium", "aromaticum", "Girofle", "Jirofo", "CRR-ANJI", [
            ("Clous de girofle — calibre export",
             "Clous d'Analanjirofo séchés au soleil, triés, humidité sous 12 %.",
             Decimal("2400"), "sac de 25 kg", Decimal("25"), Decimal("375000"), True),
        ]),
        ("Theobroma", "cacao", "Cacao", "Kakao", "CRR-DIANA", [
            ("Cacao Trinitario — fèves fermentées",
             "Fèves du Sambirano, fermentation sept jours, séchage lent.",
             Decimal("3600"), "sac de 60 kg", Decimal("60"), Decimal("780000"), True),
        ]),
        ("Coffea", "arabica", "Café arabica", "Kafe arabika", "CRR-ATSI", [
            ("Arabica des hauts plateaux — café vert",
             "Lavé, altitude 1 200 m, criblage 15, tasse propre.",
             Decimal("1800"), "sac de 50 kg", Decimal("50"), Decimal("520000"), True),
        ]),
    ]

    ACHETEURS_DE_RENTE = [
        ("Sahanala Export", Client.Type.ENTREPRISE, "Diana", "032 11 222 33"),
        ("Madagascar Spices SARL", Client.Type.ENTREPRISE, "Analanjirofo", "033 22 333 44"),
        ("Coopérative Mampiavaka", Client.Type.COOPERATIVE, "Sava", "034 33 444 55"),
        ("Épices de l'Océan Indien", Client.Type.ENTREPRISE, "Atsinanana", "032 44 555 66"),
        ("Groupement Vanille Andapa", Client.Type.COOPERATIVE, "Sava", "034 55 666 77"),
        ("Chocolaterie Robert", Client.Type.ENTREPRISE, "Analamanga", "032 77 888 99"),
    ]

    def _cultures_de_rente(self, site_principal, comptes, aleatoire):
        """Cacao, vanille, café, girofle : pas de multiplication, du commerce.

        Ces filières n'ont ni pré-base ni rangs. La récolte entre au magasin
        et se vend sur le stock disponible ; ce qui se suit, ce sont les
        quantités restantes et le rythme des ventes.
        """
        commercial = comptes[Role.COMMERCIAL]
        curateur = comptes[Role.CURATEUR]
        if Taxon.objects.filter(filiere=Filiere.RENTE).exists():
            return

        stations = {}
        for code, nom, region, commune in self.STATIONS_DE_RENTE:
            station, _ = Site.objects.get_or_create(
                code=code, defaults={"nom": nom, "region": region,
                                     "commune": commune, "point_de_retrait": True})
            stations[code] = station

        produits = []
        for genre, espece, nom_commun, nom_malgache, code_site, varietes in (
                self.ESPECES_DE_RENTE):
            station = stations[code_site]
            magasin, _ = Emplacement.objects.get_or_create(
                site=station, code=f"MAG-{code_site.split('-')[1]}",
                defaults={"libelle": f"Magasin sec — {station.commune}",
                          "type_conservation": TypeConservation.MAGASIN})
            taxon, _ = Taxon.objects.get_or_create(
                genre=genre, espece=espece, sous_taxon="",
                defaults={"nom_commun": nom_commun, "nom_malgache": nom_malgache,
                          "culture": nom_commun, "domaine": Domaine.VEGETAL})
            if taxon.filiere != Filiere.RENTE:
                taxon.filiere = Filiere.RENTE
                taxon.save(update_fields=["filiere", "modifie_le"])

            for rang, (nom, description, stock, conditionnement,
                       par_unite, prix, publie) in enumerate(varietes, start=1):
                numero = f"{nom_commun[:3].upper()}-{aleatoire.randint(10000, 99999)}"
                accession = Accession.objects.create(
                    numero=numero, taxon=taxon, nom_accession=nom.split(" — ")[0],
                    site_detenteur=station,
                    statut_biologique=StatutBiologique.LOCALE,
                    pays_origine="MDG", visible_catalogue=True,
                    disponible_distribution=False, atouts=description,
                    lieu_collecte=station.commune,
                    cree_par=curateur, modifie_par=curateur)
                lot = Lot.objects.create(
                    accession=accession, code=f"{numero}-L{rang}",
                    emplacement=magasin, usage=Lot.Usage.COMMERCIAL,
                    quantite=stock, unite=Lot.Unite.KG,
                    date_entree=timezone.localdate() - datetime.timedelta(
                        days=aleatoire.randint(20, 160)),
                    remarques="Lot marchand, campagne en cours.",
                    cree_par=curateur, modifie_par=curateur)
                produits.append(Produit.objects.create(
                    # Les noms de variété portent déjà la culture (« Clous de
                    # girofle », « Arabica des hauts plateaux ») : préfixer par
                    # l'espèce donnait « Vanille — Vanille rouge — … ».
                    nom=nom,
                    categorie=Produit.Categorie.TRANSFORME,
                    domaine=Domaine.VEGETAL, description=description,
                    accession=accession, lot=lot,
                    conditionnement=conditionnement, quantite_par_unite=par_unite,
                    prix=prix, vente_au_poids=True,
                    prix_par_kg=(prix / par_unite * Decimal("1.15")).quantize(
                        Decimal("1")),
                    quantite_min_g=500, pas_g=500,
                    site_retrait=station, publie=publie,
                    saison="Selon campagne de récolte",
                    cree_par=commercial, modifie_par=commercial))

        acheteurs = []
        for nom, type_client, region, telephone in self.ACHETEURS_DE_RENTE:
            client, _ = Client.objects.get_or_create(
                nom=nom, defaults={"type": type_client, "region": region,
                                   "telephone": telephone})
            acheteurs.append(client)

        self._ventes_de_rente(produits, acheteurs, commercial, aleatoire)

    def _ventes_de_rente(self, produits, acheteurs, commercial, aleatoire):
        """Quatorze mois de ventes, pour que les trois périodes disent
        chacune quelque chose de différent.

        Les états sont volontairement mélangés : payées, en attente, une
        annulée. Un jeu où tout est payé ne montrerait jamais l'écart entre
        ce qui est vendu et ce qui est rentré, qui est le fond de l'écran.
        """
        vendables = [produit for produit in produits
                     if produit.publie and produit.lot.quantite > 0]
        if not vendables:
            return

        # Les dates d'abord, puis un produit par date à tour de rôle. Avec
        # quatre produits, un tirage purement aléatoire laissait régulièrement
        # la vanille sans la moindre vente sur l'année — soit le contraire de
        # ce qu'un jeu de démonstration doit montrer.
        dates = list(range(6, 400, 15))
        for rang, jours in enumerate(dates):
            produit = vendables[rang % len(vendables)]
            client = aleatoire.choice(acheteurs)
            # Les gros volumes partent par camions, les huiles par bidons :
            # la quantité suit le conditionnement plutôt qu'un tirage uniforme.
            plafond = 8 if produit.quantite_par_unite >= Decimal("40") else 20
            quantite = aleatoire.randint(1, plafond)
            commande = Commande.objects.create(
                client=client, site_retrait=produit.site_retrait,
                mode_retrait=Commande.Retrait.STATION, cree_par=commercial)
            LigneCommande.objects.create(commande=commande, produit=produit,
                                         quantite=quantite)
            # Une seconde ligne de temps en temps : un exportateur groupe
            # rarement un seul produit dans un conteneur.
            if aleatoire.random() < 0.18:
                autre = aleatoire.choice([p for p in vendables if p != produit])
                LigneCommande.objects.create(
                    commande=commande, produit=autre,
                    quantite=aleatoire.randint(1, 6))

            date = timezone.now() - datetime.timedelta(
                days=jours, hours=aleatoire.randint(0, 20))
            Commande.objects.filter(pk=commande.pk).update(cree_le=date)
            commande.refresh_from_db()

            # Deux affaires qui n'aboutissent pas, posées à des dates fixes :
            # elles ne doivent compter nulle part, et il faut qu'elles soient
            # là pour qu'on le vérifie.
            # Jamais sur la seule commande récente d'un produit : l'écran
            # montrerait un café qui ne se vend pas, ce qui est faux.
            if rang in (5, 14):
                commande.statut = Commande.Statut.ANNULEE
                commande.save(update_fields=["statut"])
                continue

            # Factures ouvertes : une récente, qui est normale, et une
            # ancienne, qui est le vrai sujet. Sans elles, l'écart entre ce
            # qui est vendu et ce qui est rentré — le fond de l'écran — ne se
            # verrait sur aucune des trois périodes.
            # Une seule sur les trente derniers jours : avec deux, l'écran
            # affichait « 0 Ar encaissés », ce qui ressemble à une panne plus
            # qu'à un retard de paiement.
            if rang in (0, 4, 7, 19):
                continue

            commande.enregistrer_paiement(
                aleatoire.choice([Paiement.Mode.VIREMENT, Paiement.Mode.AU_RETRAIT,
                                  Paiement.Mode.MVOLA]),
                commande.total,
                reference=f"PAY-{date:%Y%m}-{aleatoire.randint(100, 999)}",
                utilisateur=commercial)
            # Une commande sur trois est préparée : la sortie passe alors par
            # le journal des mouvements, comme toute sortie de stock.
            if rang % 3 == 0:
                try:
                    commande.preparer(utilisateur=commercial)
                except ValidationError:
                    pass
