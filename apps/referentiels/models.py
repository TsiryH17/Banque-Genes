"""Référentiels partagés : taxons, sites, emplacements, partenaires, descripteurs."""
from django.db import models

from apps.core.models import Domaine, ModeleHorodate


class Filiere(models.TextChoices):
    """Comment une espèce arrive jusqu'au client.

    Deux chemins qui n'ont presque rien en commun. Le riz, le maïs, le haricot
    se multiplient : on part de quelques kilos gardés au froid et on monte en
    deux récoltes jusqu'aux tonnes commandées. Le cacao, la vanille, le café,
    le girofle ne passent pas par là : ce sont des cultures pérennes, la
    récolte arrive telle quelle au magasin, et ce qui compte est de vendre ce
    qui est en stock avant qu'il ne se déprécie.

    D'où deux écrans et deux raisonnements, et non un écran de multiplication
    où l'on aurait expliqué que, pour la vanille, il faut laisser les cases
    vides.
    """
    SEMENCE = "SEMENCE", "Semence multipliée"
    RENTE = "RENTE", "Culture de rente"


class Taxon(ModeleHorodate):
    """Identité biologique, du genre au sous-taxon. Codes MCPD entre parenthèses."""
    domaine = models.CharField("domaine", max_length=20, choices=Domaine.choices,
                               default=Domaine.VEGETAL)
    filiere = models.CharField(
        "filière", max_length=15, choices=Filiere.choices, default=Filiere.SEMENCE,
        db_index=True,
        help_text="Semence multipliée : pré-base, base, certifiée. Culture de "
                  "rente : vendue directement sur le stock disponible.")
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
    # Le stock marchand des cultures de rente — fèves, gousses, clous — se
    # garde au sec et à l'ombre, pas au froid. Faute de ce choix, un magasin
    # se déclarait « chambre froide », et les écrans de conservation
    # réclamaient des relevés de température qui n'ont pas lieu d'être.
    MAGASIN = "MAGASIN", "Magasin sec (stock marchand)"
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


class NiveauAdministratif(models.TextChoices):
    """Les quatre échelons du découpage malgache, du plus large au plus fin."""
    REGION = "REGION", "Région"
    DISTRICT = "DISTRICT", "District"
    COMMUNE = "COMMUNE", "Commune"
    FOKONTANY = "FOKONTANY", "Fokontany"


class Zone(ModeleHorodate):
    """Découpage administratif, issu du BD100 du FTM.

    Jusqu'ici, la région et la commune d'une parcelle étaient du texte libre :
    « Vakinankaratra », « vakinankaratra », « Vakinankaratra  » faisaient trois
    valeurs différentes, et aucune carte ne pouvait s'y appuyer. Le BD100 —
    la base de données au 1/100 000 de la Foiben-Taosarintanin'i Madagasikara —
    fournit les limites officielles ; c'est la même source que FOFIPATRIM, ce
    qui permet aux deux applications de parler du même terrain.

    Un seul modèle pour les quatre échelons, avec un parent : une hiérarchie
    s'écrit ainsi en une table, et un cinquième échelon ne demanderait pas un
    cinquième modèle.

    Les contours sont gardés en deux versions. L'original sert aux calculs
    d'appartenance — « cette parcelle est-elle dans la commune déclarée ? » —
    et doit rester fidèle au relevé. La version simplifiée sert à l'affichage :
    envoyer au navigateur les milliers de points d'un contour au 1/100 000
    pour le dessiner sur deux centimètres d'écran serait du gaspillage.
    """

    code = models.CharField("code", max_length=30, unique=True)
    nom = models.CharField("nom", max_length=150, db_index=True)
    niveau = models.CharField("niveau", max_length=15,
                              choices=NiveauAdministratif.choices, db_index=True)
    parent = models.ForeignKey("self", null=True, blank=True, on_delete=models.CASCADE,
                               related_name="enfants", verbose_name="rattachée à")
    contour = models.JSONField(
        "contour", default=list, blank=True,
        help_text="Anneaux de points [latitude, longitude], tels qu'importés.")
    contour_simplifie = models.JSONField(
        "contour simplifié", default=list, blank=True,
        help_text="Même contour allégé, pour l'affichage cartographique.")
    latitude = models.DecimalField("latitude du centre", max_digits=9, decimal_places=5,
                                   null=True, blank=True)
    longitude = models.DecimalField("longitude du centre", max_digits=9,
                                    decimal_places=5, null=True, blank=True)
    source = models.CharField("source", max_length=60, default="BD100",
                              help_text="Jeu de données d'origine et sa version.")
    actif = models.BooleanField("actif", default=True)

    class Meta:
        verbose_name = "zone administrative"
        verbose_name_plural = "zones administratives"
        ordering = ["niveau", "nom"]
        indexes = [models.Index(fields=["niveau", "parent"]),
                   models.Index(fields=["nom"])]

    def __str__(self):
        return f"{self.nom} ({self.get_niveau_display()})"

    @property
    def chemin(self):
        """Fil complet, du fokontany à la région : « Ambohibary · Betafo · … »."""
        morceaux, zone, garde = [], self, 0
        while zone is not None and garde < 6:
            morceaux.append(zone.nom)
            zone = zone.parent
            garde += 1
        return " · ".join(morceaux)

    def ancetre(self, niveau):
        """Zone de ce niveau dans la lignée, ou None."""
        zone, garde = self, 0
        while zone is not None and garde < 6:
            if zone.niveau == niveau:
                return zone
            zone = zone.parent
            garde += 1
        return None

    @classmethod
    def contenant(cls, latitude, longitude, niveau=None):
        """La zone la plus fine dont le contour renferme ce point, ou None.

        La recherche descend la hiérarchie au lieu de balayer tous les
        niveaux : la commune se cherche parmi 1 578 contours, puis le
        fokontany parmi la dizaine que cette commune contient — au lieu
        de 17 455. Sur un découpage complet, c'est la différence entre
        une réponse immédiate et plusieurs secondes.

        `niveau` arrête la descente à l'échelon voulu.
        """
        from apps.referentiels import bd100

        if latitude is None or longitude is None:
            return None
        latitude, longitude = float(latitude), float(longitude)

        trouvee, parent = None, None
        for echelon in (NiveauAdministratif.REGION, NiveauAdministratif.DISTRICT,
                        NiveauAdministratif.COMMUNE, NiveauAdministratif.FOKONTANY):
            candidates = cls.objects.filter(niveau=echelon, actif=True)
            candidates = (candidates.filter(parent=parent) if parent
                          else candidates.filter(parent__isnull=True)
                          if echelon == NiveauAdministratif.REGION
                          else candidates)
            suivante = None
            for zone in candidates:
                if bd100.dans_anneaux(zone.contour, latitude, longitude):
                    suivante = zone
                    break
            if suivante is None:
                # Un échelon peut manquer sans que les suivants manquent :
                # on s'arrête là plutôt que de repartir de zéro, et on rend
                # le plus fin niveau atteint.
                break
            trouvee, parent = suivante, suivante
            if niveau and echelon == niveau:
                break
        return trouvee

    @property
    def localisee(self):
        return bool(self.contour) or (self.latitude is not None
                                      and self.longitude is not None)
