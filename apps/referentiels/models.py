"""Référentiels partagés : taxons, sites, emplacements, partenaires, descripteurs."""
from django.db import models

from apps.core.models import Domaine, ModeleHorodate


class Taxon(ModeleHorodate):
    """Identité biologique, du genre au sous-taxon. Codes MCPD entre parenthèses."""
    domaine = models.CharField("domaine", max_length=20, choices=Domaine.choices,
                               default=Domaine.VEGETAL)
    genre = models.CharField("genre (GENUS)", max_length=100)
    espece = models.CharField("espèce (SPECIES)", max_length=100, blank=True)
    sous_taxon = models.CharField("sous-taxon (SUBTAXA)", max_length=100, blank=True)
    nom_commun = models.CharField("nom commun (CROPNAME)", max_length=150)
    nom_malgache = models.CharField("nom malgache", max_length=150, blank=True)
    culture = models.CharField("culture", max_length=100, blank=True,
                               help_text="Regroupement utilisé dans le catalogue.")
    seuil_germination = models.PositiveSmallIntegerField(
        "seuil de germination (%)", null=True, blank=True,
        help_text="Laisser vide pour utiliser le seuil général du paramétrage.")

    class Meta:
        verbose_name = "taxon"
        verbose_name_plural = "taxons"
        ordering = ["genre", "espece"]
        constraints = [models.UniqueConstraint(
            fields=["genre", "espece", "sous_taxon"], name="taxon_unique")]

    def __str__(self):
        return " ".join(p for p in [self.genre, self.espece, self.sous_taxon] if p)


class Site(ModeleHorodate):
    """Station, centre régional ou laboratoire détenteur d'une collection."""
    code = models.CharField("code", max_length=20, unique=True,
                            help_text="Code interne ou code FAO WIEWS (ex. MDG036).")
    nom = models.CharField("nom", max_length=200)
    region = models.CharField("région", max_length=100, blank=True)
    commune = models.CharField("commune", max_length=100, blank=True)
    latitude = models.DecimalField("latitude", max_digits=9, decimal_places=5,
                                   null=True, blank=True)
    longitude = models.DecimalField("longitude", max_digits=9, decimal_places=5,
                                    null=True, blank=True)
    point_de_retrait = models.BooleanField("point de retrait des commandes", default=False)
    actif = models.BooleanField("actif", default=True)

    class Meta:
        verbose_name = "site"
        verbose_name_plural = "sites"
        ordering = ["nom"]

    def __str__(self):
        return f"{self.nom} ({self.code})"


class TypeConservation(models.TextChoices):
    CHAMBRE_FROIDE = "CHAMBRE_FROIDE", "Semences — chambre froide (court/moyen terme)"
    CONGELATEUR = "CONGELATEUR", "Semences — congélateur (long terme)"
    CHAMP = "CHAMP", "Collection au champ"
    IN_VITRO = "IN_VITRO", "In vitro"
    CRYO = "CRYO", "Cryoconservation"
    VIVANT = "VIVANT", "Animaux vivants (troupeau, bassin)"
    AUTRE = "AUTRE", "Autre"


class Emplacement(ModeleHorodate):
    """Position physique, en arborescence : chambre › étagère › boîte, ou parcelle."""
    site = models.ForeignKey(Site, on_delete=models.PROTECT,
                             related_name="emplacements", verbose_name="site")
    parent = models.ForeignKey("self", null=True, blank=True, on_delete=models.CASCADE,
                               related_name="enfants", verbose_name="emplacement parent")
    code = models.CharField("code", max_length=50)
    libelle = models.CharField("libellé", max_length=150, blank=True)
    type_conservation = models.CharField("type de conservation", max_length=20,
                                         choices=TypeConservation.choices,
                                         default=TypeConservation.CHAMBRE_FROIDE)

    class Meta:
        verbose_name = "emplacement"
        verbose_name_plural = "emplacements"
        ordering = ["site", "code"]
        constraints = [models.UniqueConstraint(fields=["site", "code"],
                                               name="emplacement_unique_par_site")]

    def __str__(self):
        return f"{self.site.code} · {self.chemin()}"

    def chemin(self):
        """Chemin lisible, de la racine à l'emplacement : « CF1 › B › boîte 12 »."""
        element, parties = self, []
        while element is not None:
            parties.append(element.code)
            element = element.parent
        return " › ".join(reversed(parties))


class Partenaire(ModeleHorodate):
    """Donneur, collecteur ou institution bénéficiaire."""

    class Type(models.TextChoices):
        COLLECTEUR = "COLLECTEUR", "Collecteur"
        DONNEUR = "DONNEUR", "Donneur"
        INSTITUTION = "INSTITUTION", "Institution"
        PRODUCTEUR = "PRODUCTEUR", "Producteur ou coopérative"

    nom = models.CharField("nom", max_length=200)
    type = models.CharField("type", max_length=20, choices=Type.choices,
                            default=Type.INSTITUTION)
    pays = models.CharField("pays", max_length=100, default="Madagascar")
    code_wiews = models.CharField("code WIEWS", max_length=20, blank=True)
    contact = models.CharField("contact", max_length=200, blank=True)

    class Meta:
        verbose_name = "partenaire"
        verbose_name_plural = "partenaires"
        ordering = ["nom"]

    def __str__(self):
        return self.nom


class Descripteur(ModeleHorodate):
    """Caractère observé. Les champs propres à chaque domaine passent par ici,
    ce qui évite de modifier la base à chaque nouvelle recherche."""

    class TypeValeur(models.TextChoices):
        TEXTE = "TEXTE", "Texte"
        NOMBRE = "NOMBRE", "Nombre"
        LISTE = "LISTE", "Liste de valeurs"
        BOOLEEN = "BOOLEEN", "Oui / Non"
        DATE = "DATE", "Date"

    code = models.CharField("code", max_length=50, unique=True)
    libelle = models.CharField("libellé", max_length=200)
    domaine = models.CharField("domaine", max_length=20, choices=Domaine.choices,
                               blank=True, help_text="Vide = tous les domaines.")
    culture = models.CharField("culture", max_length=100, blank=True)
    type_valeur = models.CharField("type de valeur", max_length=10,
                                   choices=TypeValeur.choices, default=TypeValeur.TEXTE)
    unite = models.CharField("unité", max_length=30, blank=True)
    options = models.JSONField("options", default=list, blank=True,
                               help_text="Valeurs possibles pour un descripteur de type liste.")
    ordre = models.PositiveSmallIntegerField("ordre d'affichage", default=100)

    class Meta:
        verbose_name = "descripteur"
        verbose_name_plural = "descripteurs"
        ordering = ["domaine", "ordre", "libelle"]

    def __str__(self):
        return f"{self.libelle} ({self.code})"
