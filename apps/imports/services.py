"""Lecture du gabarit de collecte Excel et création des accessions et des lots.

Le fichier attendu est celui envoyé aux départements : un onglet « Accessions »,
un onglet « Stocks », un onglet « Produits à vendre ». La ligne 3 porte les
libellés, la ligne 4 les codes MCPD, la ligne 5 l'exemple, et les données
commencent en ligne 6.
"""
from __future__ import annotations

import datetime
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation

from django.db import transaction
from openpyxl import load_workbook

from apps.conservation.models import Accession, Lot, StatutBiologique
from apps.referentiels.models import Emplacement, Partenaire, Site, Taxon, TypeConservation

PREMIERE_LIGNE_DONNEES = 6

# Libellé de la colonne dans le gabarit -> nom interne.
COLONNES_ACCESSIONS = {
    "Domaine *": "domaine",
    "N° d'accession *": "numero",
    "Département / station détenteur *": "site",
    "Genre *": "genre",
    "Espèce": "espece",
    "Sous-taxon": "sous_taxon",
    "Culture / nom commun *": "culture",
    "Nom de la variété, race ou nom local": "nom_accession",
    "Statut biologique": "statut_biologique",
    "Pays d'origine": "pays_origine",
    "Lieu de collecte (région, commune, site)": "lieu_collecte",
    "Latitude (degrés décimaux)": "latitude",
    "Longitude (degrés décimaux)": "longitude",
    "Altitude (m)": "altitude",
    "Date d'acquisition ou de collecte": "date_acquisition",
    "Collecteur ou donneur": "collecteur",
    "N° chez le donneur": "numero_donneur",
    "Type de conservation": "type_conservation",
    "Duplication de sécurité (où ?)": "duplication_site",
    "Disponible à la distribution ?": "disponible_distribution",
    "Publiable sur le catalogue public ?": "visible_catalogue",
    "Observations": "remarques",
}

COLONNES_STOCKS = {
    "N° d'accession *": "numero",
    "N° de lot": "code",
    "Site / station *": "site",
    "Emplacement précis": "emplacement",
    "Type de conservation": "type_conservation",
    "Quantité *": "quantite",
    "Unité *": "unite",
    "Date d'entrée du lot": "date_entree",
    "Date du dernier test de viabilité": "date_dernier_test",
    "Taux de viabilité / germination (%)": "dernier_taux",
    "Usage du lot": "usage",
    "Observations": "remarques",
}

DOMAINES = {
    "végétal (cultures)": "VEGETAL", "vegetal (cultures)": "VEGETAL", "végétal": "VEGETAL",
    "forestier": "FORESTIER",
    "animal (élevage)": "ANIMAL", "animal (elevage)": "ANIMAL", "animal": "ANIMAL",
    "aquacole": "AQUACOLE",
}

STATUTS_BIOLOGIQUES = {
    "sauvage": StatutBiologique.SAUVAGE,
    "variété ou race locale": StatutBiologique.LOCALE,
    "matériel de sélection (lignée, population)": StatutBiologique.SELECTION,
    "variété ou race améliorée": StatutBiologique.AMELIOREE,
    "autre / inconnu": StatutBiologique.INCONNU,
}

TYPES_CONSERVATION = {
    "semences – chambre froide (court/moyen terme)": TypeConservation.CHAMBRE_FROIDE,
    "semences - chambre froide (court/moyen terme)": TypeConservation.CHAMBRE_FROIDE,
    "semences – congélateur (long terme)": TypeConservation.CONGELATEUR,
    "semences - congélateur (long terme)": TypeConservation.CONGELATEUR,
    "collection au champ": TypeConservation.CHAMP,
    "in vitro": TypeConservation.IN_VITRO,
    "cryoconservation": TypeConservation.CRYO,
    "animaux vivants (troupeau, bassin)": TypeConservation.VIVANT,
    "autre": TypeConservation.AUTRE,
}

UNITES = {
    "g": Lot.Unite.G, "kg": Lot.Unite.KG, "nombre de graines": Lot.Unite.GRAINES,
    "plants": Lot.Unite.PLANTS, "vitroplants": Lot.Unite.VITROPLANTS,
    "boutures": Lot.Unite.BOUTURES, "têtes": Lot.Unite.TETES,
    "géniteurs": Lot.Unite.GENITEURS, "alevins": Lot.Unite.ALEVINS,
    "doses": Lot.Unite.DOSES,
}

USAGES = {
    "conservation": Lot.Usage.CONSERVATION,
    "multiplication / régénération": Lot.Usage.MULTIPLICATION,
    "multiplication": Lot.Usage.MULTIPLICATION,
    "commercial": Lot.Usage.COMMERCIAL,
}

OUI = {"oui", "o", "yes", "true", "1", "vrai"}


@dataclass
class Rapport:
    """Ce que l'import a fait, ligne par ligne."""
    lignes_lues: int = 0
    crees: int = 0
    mis_a_jour: int = 0
    rejets: list = field(default_factory=list)
    sites_crees: list = field(default_factory=list)
    hors_perimetre: int = 0

    @property
    def acceptes(self):
        return self.crees + self.mis_a_jour

    def rejeter(self, numero_ligne, donnees, message):
        self.rejets.append({"ligne": numero_ligne, "donnees": donnees,
                            "erreurs": [message] if isinstance(message, str) else message})

    def en_dictionnaire(self):
        return {"lignes_lues": self.lignes_lues, "crees": self.crees,
                "mis_a_jour": self.mis_a_jour, "acceptes": self.acceptes,
                "rejetes": len(self.rejets), "sites_crees": self.sites_crees,
                "hors_perimetre": self.hors_perimetre}


# --- Petits convertisseurs tolérants ---------------------------------------

def _texte(valeur):
    if valeur is None:
        return ""
    return str(valeur).strip()


def _cle(valeur):
    return _texte(valeur).lower()


def _decimal(valeur, champ, erreurs):
    if valeur in (None, ""):
        return None
    try:
        return Decimal(str(valeur).replace(",", ".").replace(" ", ""))
    except (InvalidOperation, ValueError):
        erreurs.append(f"{champ} : « {valeur} » n'est pas un nombre.")
        return None


def _entier(valeur, champ, erreurs):
    nombre = _decimal(valeur, champ, erreurs)
    return int(nombre) if nombre is not None else None


def _date(valeur, champ, erreurs):
    if valeur in (None, ""):
        return None
    if isinstance(valeur, datetime.datetime):
        return valeur.date()
    if isinstance(valeur, datetime.date):
        return valeur
    for forme in ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y", "%d/%m/%y"):
        try:
            return datetime.datetime.strptime(str(valeur).strip(), forme).date()
        except ValueError:
            continue
    erreurs.append(f"{champ} : date « {valeur} » illisible (attendu JJ/MM/AAAA).")
    return None


def _lire_entetes(feuille, correspondances):
    """Associe chaque colonne du fichier au nom interne, d'après la ligne 3."""
    index = {}
    for colonne in range(1, feuille.max_column + 1):
        libelle = _texte(feuille.cell(row=3, column=colonne).value)
        if libelle in correspondances:
            index[correspondances[libelle]] = colonne
    return index


def _valeurs_ligne(feuille, ligne, index):
    return {nom: feuille.cell(row=ligne, column=colonne).value
            for nom, colonne in index.items()}


def _ligne_vide(valeurs):
    return all(_texte(valeur) == "" for valeur in valeurs.values())


def _perimetre(utilisateur):
    """Sites que l'utilisateur voit. None = aucune restriction."""
    if utilisateur is None or utilisateur.voit_tout:
        return None
    sites = set(utilisateur.sites.values_list("pk", flat=True))
    return sites or None


def _site_du_fichier(nom, rapport, perimetre, ids_crees):
    """Retrouve le site nommé dans le fichier, ou le crée.

    Un site créé à l'import est ajouté au périmètre de celui qui importe :
    sinon il ne verrait pas les lignes qu'il vient lui-même d'enregistrer.
    Un site qui existait déjà, hors de son périmètre, ne lui est pas ouvert :
    le rapport le signale pour qu'il demande l'accès.
    """
    site, cree = Site.objects.get_or_create(
        nom=nom, defaults={"code": nom[:20].upper().replace(" ", "_")})
    if cree:
        ids_crees.add(site.pk)
        if site.nom not in rapport.sites_crees:
            rapport.sites_crees.append(site.nom)
    elif (perimetre is not None and site.pk not in perimetre
          and site.pk not in ids_crees):
        # Un site créé plus haut dans le même fichier n'est pas « hors périmètre ».
        rapport.hors_perimetre += 1
    return site


# --- Import des accessions --------------------------------------------------

def importer_accessions(chemin, utilisateur=None, simulation=False):
    classeur = load_workbook(chemin, data_only=True)
    if "Accessions" not in classeur.sheetnames:
        raise ValueError("Le fichier ne contient pas d'onglet « Accessions ». "
                         "Utilisez le gabarit de collecte du FOFIFA.")
    feuille = classeur["Accessions"]
    index = _lire_entetes(feuille, COLONNES_ACCESSIONS)
    manquantes = {"numero", "genre", "culture", "site"} - set(index)
    if manquantes:
        raise ValueError("Colonnes obligatoires absentes : " + ", ".join(sorted(manquantes)))

    rapport = Rapport()
    perimetre = _perimetre(utilisateur)
    ids_crees = set()
    with transaction.atomic():
        for ligne in range(PREMIERE_LIGNE_DONNEES, feuille.max_row + 1):
            valeurs = _valeurs_ligne(feuille, ligne, index)
            if _ligne_vide(valeurs):
                continue
            rapport.lignes_lues += 1
            erreurs = []
            brut = {nom: _texte(valeur) for nom, valeur in valeurs.items()}

            numero = _texte(valeurs.get("numero"))
            if not numero:
                rapport.rejeter(ligne, brut, "Le numéro d'accession est obligatoire.")
                continue
            genre = _texte(valeurs.get("genre"))
            if not genre:
                erreurs.append("Le genre est obligatoire.")
            culture = _texte(valeurs.get("culture"))
            if not culture:
                erreurs.append("La culture / nom commun est obligatoire.")

            domaine = DOMAINES.get(_cle(valeurs.get("domaine")), "VEGETAL")
            nom_site = _texte(valeurs.get("site"))
            if not nom_site:
                erreurs.append("Le département / station détenteur est obligatoire.")

            latitude = _decimal(valeurs.get("latitude"), "Latitude", erreurs)
            longitude = _decimal(valeurs.get("longitude"), "Longitude", erreurs)
            if latitude is not None and not (-90 <= latitude <= 90):
                erreurs.append("Latitude hors limites (-90 à 90).")
            if longitude is not None and not (-180 <= longitude <= 180):
                erreurs.append("Longitude hors limites (-180 à 180).")
            altitude = _entier(valeurs.get("altitude"), "Altitude", erreurs)
            date_acquisition = _date(valeurs.get("date_acquisition"), "Date de collecte",
                                     erreurs)
            if erreurs:
                rapport.rejeter(ligne, brut, erreurs)
                continue

            taxon, _ = Taxon.objects.get_or_create(
                genre=genre, espece=_texte(valeurs.get("espece")),
                sous_taxon=_texte(valeurs.get("sous_taxon")),
                defaults={"nom_commun": culture, "domaine": domaine, "culture": culture})
            site = _site_du_fichier(nom_site, rapport, perimetre, ids_crees)
            collecteur = None
            if _texte(valeurs.get("collecteur")):
                collecteur, _ = Partenaire.objects.get_or_create(
                    nom=_texte(valeurs.get("collecteur")),
                    defaults={"type": Partenaire.Type.COLLECTEUR})

            champs = {
                "domaine": domaine, "taxon": taxon, "site_detenteur": site,
                "nom_accession": _texte(valeurs.get("nom_accession")),
                "statut_biologique": STATUTS_BIOLOGIQUES.get(
                    _cle(valeurs.get("statut_biologique")), StatutBiologique.INCONNU),
                "pays_origine": _texte(valeurs.get("pays_origine")) or "Madagascar",
                "lieu_collecte": _texte(valeurs.get("lieu_collecte")),
                "latitude": latitude, "longitude": longitude, "altitude": altitude,
                "date_acquisition": date_acquisition,
                "collecteur": collecteur,
                "numero_donneur": _texte(valeurs.get("numero_donneur")),
                "type_conservation": TYPES_CONSERVATION.get(
                    _cle(valeurs.get("type_conservation")), TypeConservation.CHAMBRE_FROIDE),
                "duplication_site": _texte(valeurs.get("duplication_site")),
                "disponible_distribution": _cle(valeurs.get("disponible_distribution")) in OUI,
                "visible_catalogue": _cle(valeurs.get("visible_catalogue")) in OUI,
                "remarques": _texte(valeurs.get("remarques")),
                "modifie_par": utilisateur,
            }
            accession = Accession.objects.filter(numero=numero).first()
            if accession:
                for nom, valeur in champs.items():
                    setattr(accession, nom, valeur)
                accession.save()
                rapport.mis_a_jour += 1
            else:
                Accession.objects.create(numero=numero, cree_par=utilisateur, **champs)
                rapport.crees += 1

        if simulation:
            transaction.set_rollback(True)
    if not simulation and utilisateur is not None and ids_crees:
        utilisateur.sites.add(*ids_crees)
    return rapport


# --- Import des stocks ------------------------------------------------------

def importer_stocks(chemin, utilisateur=None, simulation=False):
    classeur = load_workbook(chemin, data_only=True)
    if "Stocks" not in classeur.sheetnames:
        raise ValueError("Le fichier ne contient pas d'onglet « Stocks ».")
    feuille = classeur["Stocks"]
    index = _lire_entetes(feuille, COLONNES_STOCKS)
    manquantes = {"numero", "site", "quantite", "unite"} - set(index)
    if manquantes:
        raise ValueError("Colonnes obligatoires absentes : " + ", ".join(sorted(manquantes)))

    rapport = Rapport()
    perimetre = _perimetre(utilisateur)
    ids_crees = set()
    with transaction.atomic():
        for ligne in range(PREMIERE_LIGNE_DONNEES, feuille.max_row + 1):
            valeurs = _valeurs_ligne(feuille, ligne, index)
            if _ligne_vide(valeurs):
                continue
            rapport.lignes_lues += 1
            erreurs = []
            brut = {nom: _texte(valeur) for nom, valeur in valeurs.items()}

            numero = _texte(valeurs.get("numero"))
            accession = Accession.objects.filter(numero=numero).first()
            if not accession:
                rapport.rejeter(
                    ligne, brut,
                    f"Aucune accession « {numero} » : importez d'abord l'onglet Accessions.")
                continue

            quantite = _decimal(valeurs.get("quantite"), "Quantité", erreurs)
            if quantite is None:
                erreurs.append("La quantité est obligatoire.")
            elif quantite < 0:
                erreurs.append("La quantité ne peut pas être négative.")
            unite = UNITES.get(_cle(valeurs.get("unite")))
            if not unite:
                erreurs.append(f"Unité « {_texte(valeurs.get('unite'))} » inconnue.")
            taux = _entier(valeurs.get("dernier_taux"), "Taux de germination", erreurs)
            if taux is not None and not (0 <= taux <= 100):
                erreurs.append("Le taux de germination doit être compris entre 0 et 100.")
            date_entree = _date(valeurs.get("date_entree"), "Date d'entrée", erreurs)
            date_test = _date(valeurs.get("date_dernier_test"), "Date du dernier test",
                              erreurs)
            if erreurs:
                rapport.rejeter(ligne, brut, erreurs)
                continue

            nom_site = _texte(valeurs.get("site"))
            site = _site_du_fichier(nom_site, rapport, perimetre, ids_crees)
            code_emplacement = _texte(valeurs.get("emplacement")) or "NON_PRECISE"
            emplacement, _ = Emplacement.objects.get_or_create(
                site=site, code=code_emplacement[:50],
                defaults={"libelle": code_emplacement,
                          "type_conservation": TYPES_CONSERVATION.get(
                              _cle(valeurs.get("type_conservation")),
                              TypeConservation.CHAMBRE_FROIDE)})

            code_lot = _texte(valeurs.get("code")) or f"{numero}-01"
            lot, cree = Lot.objects.update_or_create(
                accession=accession, code=code_lot,
                defaults={"emplacement": emplacement, "quantite": quantite, "unite": unite,
                          "usage": USAGES.get(_cle(valeurs.get("usage")),
                                              Lot.Usage.CONSERVATION),
                          "date_entree": date_entree, "dernier_taux": taux,
                          "date_dernier_test": date_test,
                          "remarques": _texte(valeurs.get("remarques")),
                          "modifie_par": utilisateur})
            if cree:
                rapport.crees += 1
            else:
                rapport.mis_a_jour += 1

        if simulation:
            transaction.set_rollback(True)
    if not simulation and utilisateur is not None and ids_crees:
        utilisateur.sites.add(*ids_crees)
    return rapport
