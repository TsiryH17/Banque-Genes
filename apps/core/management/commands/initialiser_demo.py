"""Jeu de démonstration : collection pilote riz, agents, chambre froide.

    python manage.py initialiser_demo

Crée des comptes dont le mot de passe est « fofifa2026demo ». À n'utiliser
qu'en développement.
"""
from decimal import Decimal
import datetime
import random

from django.core.management.base import BaseCommand
from django.db import transaction

from apps.conservation.models import (Accession, Lot, StatutBiologique, TestViabilite)
from apps.core.models import Domaine, Role, Utilisateur
from apps.distribution.models import Demande, LigneDemande
from apps.referentiels.models import (Descripteur, Emplacement, Partenaire, Site, Taxon,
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

        bloques = sum(1 for lot in Lot.objects.select_related("accession__taxon")
                      if lot.bloque)
        self.stdout.write(self.style.SUCCESS(
            f"{cree_accessions} accessions créées · {Lot.objects.count()} lots · "
            f"{bloques} lots sous le seuil"))
        self.stdout.write(
            f"{Produit.objects.count()} produits · {Commande.objects.count()} commandes · "
            f"{Demande.objects.count()} demandes de germoplasme")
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
                defaults={"titulaire": "FOFIFA — Banque de gènes", "ordre": ordre})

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
