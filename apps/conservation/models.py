"""Cœur métier : accessions, lots, mouvements, viabilité, régénération."""
from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone

from apps.core.models import Domaine, ModeleHorodate
from apps.referentiels.models import (Descripteur, Emplacement, Partenaire, Site, Taxon,
                                      TypeConservation)


def _francais(quantite):
    """Quantité écrite à la française, sans décimales inutiles.

    Les messages d'erreur sont lus par des agents, pas par des machines :
    « 692 g » se lit, « 692.00 g » fait étranger sur un écran en français.
    """
    texte = f"{Decimal(quantite):,.2f}".replace(",", " ").replace(".", ",")
    return texte.rstrip("0").rstrip(",") if "," in texte else texte


class StatutBiologique(models.TextChoices):
    """Correspond au descripteur MCPD SAMPSTAT, simplifié pour la saisie."""
    SAUVAGE = "SAUVAGE", "Sauvage"
    LOCALE = "LOCALE", "Variété ou race locale"
    SELECTION = "SELECTION", "Matériel de sélection (lignée, population)"
    AMELIOREE = "AMELIOREE", "Variété ou race améliorée"
    INCONNU = "INCONNU", "Autre / inconnu"


class Accession(ModeleHorodate):
    """Une entrée du registre. Son numéro n'est jamais réutilisé : une accession
    perdue passe au statut « historique » et reste dans la base."""

    class Statut(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        HISTORIQUE = "HISTORIQUE", "Historique (perdue ou retirée)"

    numero = models.CharField("numéro d'accession (ACCENUMB)", max_length=50, unique=True)
    domaine = models.CharField("domaine", max_length=20, choices=Domaine.choices,
                               default=Domaine.VEGETAL, db_index=True)
    taxon = models.ForeignKey(Taxon, on_delete=models.PROTECT,
                              related_name="accessions", verbose_name="taxon")
    nom_accession = models.CharField("nom de la variété, race ou nom local (ACCENAME)",
                                     max_length=200, blank=True)
    statut_biologique = models.CharField("statut biologique (SAMPSTAT)", max_length=20,
                                         choices=StatutBiologique.choices,
                                         default=StatutBiologique.INCONNU)

    site_detenteur = models.ForeignKey(Site, on_delete=models.PROTECT,
                                       related_name="accessions",
                                       verbose_name="site détenteur")
    curateur = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True,
                                 on_delete=models.SET_NULL, related_name="accessions_suivies",
                                 verbose_name="curateur")

    # --- Origine et collecte : données confidentielles, jamais publiées ------
    pays_origine = models.CharField("pays d'origine (ORIGCTY)", max_length=100,
                                    default="Madagascar")
    lieu_collecte = models.CharField("lieu de collecte (COLLSITE)", max_length=255, blank=True)
    latitude = models.DecimalField("latitude (DECLATITUDE)", max_digits=9, decimal_places=5,
                                   null=True, blank=True,
                                   validators=[MinValueValidator(Decimal("-90")),
                                               MaxValueValidator(Decimal("90"))])
    longitude = models.DecimalField("longitude (DECLONGITUDE)", max_digits=9, decimal_places=5,
                                    null=True, blank=True,
                                    validators=[MinValueValidator(Decimal("-180")),
                                                MaxValueValidator(Decimal("180"))])
    altitude = models.PositiveIntegerField("altitude en m (ELEVATION)", null=True, blank=True)
    date_acquisition = models.DateField("date d'acquisition ou de collecte (ACQDATE)",
                                        null=True, blank=True)
    collecteur = models.ForeignKey(Partenaire, null=True, blank=True, on_delete=models.SET_NULL,
                                   related_name="accessions_collectees",
                                   verbose_name="collecteur (COLLNAME)")
    donneur = models.ForeignKey(Partenaire, null=True, blank=True, on_delete=models.SET_NULL,
                                related_name="accessions_donnees",
                                verbose_name="donneur (DONORNAME)")
    numero_donneur = models.CharField("numéro chez le donneur (DONORNUMB)",
                                      max_length=50, blank=True)

    # --- Conservation --------------------------------------------------------
    type_conservation = models.CharField("type de conservation (STORAGE)", max_length=20,
                                         choices=TypeConservation.choices,
                                         default=TypeConservation.CHAMBRE_FROIDE)
    duplication_site = models.CharField("duplication de sécurité (DUPLSITE)",
                                        max_length=200, blank=True)

    # --- Diffusion -----------------------------------------------------------
    # -- Conduite culturale : ce qu'un agriculteur a besoin de savoir ------
    # Renseigné par les chercheurs. Vide, la fiche publique n'affiche rien
    # plutôt qu'une rubrique creuse.
    cycle_jours = models.PositiveSmallIntegerField(
        "cycle en jours (semis à récolte)", null=True, blank=True)
    dose_par_hectare = models.DecimalField(
        "dose de semis (kg/ha)", max_digits=7, decimal_places=2, null=True, blank=True,
        help_text="Quantité de semence nécessaire pour un hectare, en semis direct. "
                  "Sert au calcul proposé à l'acheteur.")
    rendement = models.CharField("rendement observé", max_length=150, blank=True,
                                 help_text="Ex. 3 à 4 t/ha en conduite pluviale.")
    # L'altitude en clair sert à l'acheteur ; les deux bornes servent au filtre.
    altitude_min_m = models.PositiveIntegerField(
        "altitude minimale d'adaptation (m)", null=True, blank=True)
    altitude_max_m = models.PositiveIntegerField(
        "altitude maximale d'adaptation (m)", null=True, blank=True)
    zones_adaptees = models.CharField("zones et altitudes adaptées", max_length=255,
                                      blank=True,
                                      help_text="Ex. Hautes terres, 1 200 à 1 800 m.")
    atouts = models.CharField("points forts", max_length=255, blank=True,
                              help_text="Ex. précoce, bonne tenue à la verse.")
    tolerances = models.CharField("tolérances connues", max_length=255, blank=True,
                                  help_text="Ex. tolère la pyriculariose, craint le froid.")
    conseils_culture = models.TextField(
        "conseils de culture", blank=True,
        help_text="Semis, densité, fertilisation, récolte. Quelques phrases suffisent.")

    photo = models.ImageField("photo", upload_to="accessions/%Y/%m/", blank=True,
                              help_text="Grains, panicule, plante entière…")
    statut = models.CharField("statut", max_length=15, choices=Statut.choices,
                              default=Statut.ACTIVE, db_index=True)
    visible_catalogue = models.BooleanField("publiée au catalogue public", default=False)
    disponible_distribution = models.BooleanField("disponible à la distribution", default=False)
    sous_smta = models.BooleanField("relève du système multilatéral (SMTA)", default=False,
                                    help_text="Cultures couvertes par le Traité international.")
    remarques = models.TextField("observations (REMARKS)", blank=True)

    class Meta:
        verbose_name = "accession"
        verbose_name_plural = "accessions"
        ordering = ["numero"]
        indexes = [models.Index(fields=["domaine", "statut"]),
                   models.Index(fields=["visible_catalogue"])]

    def __str__(self):
        return f"{self.numero} — {self.nom_accession or self.taxon}"

    def delete(self, *args, **kwargs):
        raise ValidationError(
            "Une accession ne se supprime pas : passez son statut à « historique » "
            "pour que son numéro ne soit jamais réutilisé.")

    # -- Règles ---------------------------------------------------------------
    @property
    def seuil_germination(self):
        return self.taxon.seuil_germination or settings.SEUIL_GERMINATION_DEFAUT

    @property
    def quantite_conservation(self):
        return sum(lot.quantite for lot in self.lots.filter(usage=Lot.Usage.CONSERVATION))

    @property
    def fiche_renseignee(self):
        """Vrai dès qu'une rubrique agronomique est remplie."""
        return any([self.cycle_jours, self.rendement, self.zones_adaptees,
                    self.atouts, self.tolerances, self.conseils_culture])

    def a_alerte_viabilite(self):
        return self.lots.filter(usage=Lot.Usage.CONSERVATION).exclude(
            dernier_taux__isnull=True).filter(dernier_taux__lt=self.seuil_germination).exists()

    def donnees_mcpd(self):
        """Dictionnaire au format FAO/Bioversity, pour l'export et Genesys."""
        return {
            "ACCENUMB": self.numero,
            "GENUS": self.taxon.genre,
            "SPECIES": self.taxon.espece,
            "SUBTAXA": self.taxon.sous_taxon,
            "CROPNAME": self.taxon.nom_commun,
            "ACCENAME": self.nom_accession,
            "SAMPSTAT": self.statut_biologique,
            "ORIGCTY": self.pays_origine,
            "COLLSITE": self.lieu_collecte,
            "DECLATITUDE": str(self.latitude) if self.latitude is not None else "",
            "DECLONGITUDE": str(self.longitude) if self.longitude is not None else "",
            "ELEVATION": self.altitude or "",
            "ACQDATE": self.date_acquisition.strftime("%Y%m%d") if self.date_acquisition else "",
            "COLLNAME": self.collecteur.nom if self.collecteur else "",
            "DONORNAME": self.donneur.nom if self.donneur else "",
            "DONORNUMB": self.numero_donneur,
            "STORAGE": self.type_conservation,
            "DUPLSITE": self.duplication_site,
            "INSTCODE": self.site_detenteur.code,
            "REMARKS": self.remarques,
        }


class Lot(ModeleHorodate):
    """Quantité physique d'une accession, à un emplacement, pour un usage donné.
    Le stock de conservation et le stock commercial ne se mélangent jamais."""

    class Usage(models.TextChoices):
        CONSERVATION = "CONSERVATION", "Conservation"
        MULTIPLICATION = "MULTIPLICATION", "Multiplication / régénération"
        COMMERCIAL = "COMMERCIAL", "Commercial"

    class Unite(models.TextChoices):
        G = "G", "g"
        KG = "KG", "kg"
        GRAINES = "GRAINES", "nombre de graines"
        PLANTS = "PLANTS", "plants"
        VITROPLANTS = "VITROPLANTS", "vitroplants"
        BOUTURES = "BOUTURES", "boutures"
        TETES = "TETES", "têtes"
        GENITEURS = "GENITEURS", "géniteurs"
        ALEVINS = "ALEVINS", "alevins"
        DOSES = "DOSES", "doses"

    accession = models.ForeignKey(Accession, on_delete=models.PROTECT,
                                  related_name="lots", verbose_name="accession")
    code = models.CharField("code du lot", max_length=50)
    emplacement = models.ForeignKey(Emplacement, on_delete=models.PROTECT,
                                    related_name="lots", verbose_name="emplacement")
    usage = models.CharField("usage", max_length=20, choices=Usage.choices,
                             default=Usage.CONSERVATION, db_index=True)
    quantite = models.DecimalField("quantité", max_digits=12, decimal_places=2, default=0,
                                   validators=[MinValueValidator(Decimal("0"))])
    unite = models.CharField("unité", max_length=15, choices=Unite.choices, default=Unite.G)
    date_entree = models.DateField("date d'entrée du lot", null=True, blank=True)

    # Recopié depuis le dernier test de viabilité, pour filtrer et alerter vite.
    dernier_taux = models.PositiveSmallIntegerField("dernier taux de germination (%)",
                                                    null=True, blank=True)
    date_dernier_test = models.DateField("date du dernier test", null=True, blank=True)
    remarques = models.TextField("observations", blank=True)

    class Meta:
        verbose_name = "lot"
        verbose_name_plural = "lots"
        ordering = ["accession__numero", "code"]
        constraints = [models.UniqueConstraint(fields=["accession", "code"],
                                               name="lot_unique_par_accession")]

    def __str__(self):
        return f"{self.accession.numero} · {self.code}"

    # -- Règles ---------------------------------------------------------------
    @property
    def vendable(self):
        """Seul un lot commercial alimente la boutique."""
        return self.usage == self.Usage.COMMERCIAL

    @property
    def sous_seuil_viabilite(self):
        if self.dernier_taux is None:
            return False
        return self.dernier_taux < self.accession.seuil_germination

    @property
    def quantite_critique(self):
        unites_comptees = {self.Unite.GRAINES, self.Unite.PLANTS, self.Unite.VITROPLANTS,
                           self.Unite.BOUTURES, self.Unite.TETES, self.Unite.GENITEURS}
        if self.unite not in unites_comptees:
            return False
        return self.quantite < settings.SEUIL_QUANTITE_CRITIQUE

    @property
    def bloque(self):
        """Un lot sous le seuil est bloqué à la distribution et signalé pour régénération."""
        return self.sous_seuil_viabilite or self.quantite_critique

    @property
    def prochain_test_du(self):
        if not self.date_dernier_test:
            return None
        return self.date_dernier_test.replace(
            year=self.date_dernier_test.year + settings.PERIODICITE_TEST_VIABILITE_ANS)

    def clean(self):
        if self.quantite is not None and self.quantite < 0:
            raise ValidationError({"quantite": "La quantité ne peut pas être négative."})

    def sortir(self, quantite, motif, utilisateur=None, reference="",
               beneficiaire=None, destination="", etape=None):
        """Sortie de matériel. Refuse de servir un lot bloqué ou insuffisant."""
        quantite = Decimal(str(quantite))
        if quantite <= 0:
            raise ValidationError("La quantité à sortir doit être positive.")
        if self.bloque:
            raise ValidationError(
                f"Lot {self.code} bloqué : viabilité ou quantité sous le seuil. "
                "Planifiez une régénération avant toute sortie.")
        if quantite > self.quantite:
            raise ValidationError(
                f"Stock insuffisant : {_francais(self.quantite)} "
                f"{self.get_unite_display()} disponibles, "
                f"{_francais(quantite)} {self.get_unite_display()} demandés.")
        self.quantite -= quantite
        self.save(update_fields=["quantite", "modifie_le"])
        return Mouvement.objects.create(
            lot=self, type=Mouvement.Type.SORTIE, quantite=quantite, motif=motif,
            reference=reference, utilisateur=utilisateur, beneficiaire=beneficiaire,
            destination=destination, etape=etape, solde_apres=self.quantite)

    def entrer(self, quantite, motif, utilisateur=None, reference="",
               beneficiaire=None, destination="", etape=None):
        quantite = Decimal(str(quantite))
        if quantite <= 0:
            raise ValidationError("La quantité à entrer doit être positive.")
        self.quantite += quantite
        self.save(update_fields=["quantite", "modifie_le"])
        return Mouvement.objects.create(
            lot=self, type=Mouvement.Type.ENTREE, quantite=quantite, motif=motif,
            reference=reference, utilisateur=utilisateur, beneficiaire=beneficiaire,
            destination=destination, etape=etape, solde_apres=self.quantite)

    def ajuster(self, nouvelle_quantite, motif, utilisateur=None, reference=""):
        """Corrige la quantité après inventaire, en laissant une trace.

        Le seul chemin autorisé pour écrire directement une quantité. Un écart
        d'inventaire est une information : il dit qu'il manque quelque chose,
        et il doit se lire dans le journal comme le reste.
        """
        nouvelle_quantite = Decimal(str(nouvelle_quantite))
        if nouvelle_quantite < 0:
            raise ValidationError("La quantité ne peut pas être négative.")
        if not (motif or "").strip():
            raise ValidationError(
                "Un ajustement d'inventaire demande un motif : sans lui, une "
                "quantité modifiée est indiscernable d'une sortie dissimulée.")
        ecart = nouvelle_quantite - self.quantite
        if ecart == 0:
            return None
        self.quantite = nouvelle_quantite
        self.save(update_fields=["quantite", "modifie_le"])
        return Mouvement.objects.create(
            lot=self, type=Mouvement.Type.AJUSTEMENT, quantite=ecart, motif=motif,
            reference=reference, utilisateur=utilisateur, solde_apres=self.quantite)


class Mouvement(models.Model):
    """Historique de toutes les entrées et sorties : qui, quoi, quand, pourquoi."""

    class Type(models.TextChoices):
        ENTREE = "ENTREE", "Entrée"
        SORTIE = "SORTIE", "Sortie"
        TRANSFERT = "TRANSFERT", "Transfert"
        AJUSTEMENT = "AJUSTEMENT", "Ajustement d'inventaire"

    lot = models.ForeignKey(Lot, on_delete=models.PROTECT,
                            related_name="mouvements", verbose_name="lot")
    type = models.CharField("type", max_length=15, choices=Type.choices)
    quantite = models.DecimalField("quantité", max_digits=12, decimal_places=2)
    motif = models.CharField("motif", max_length=255)
    reference = models.CharField("référence", max_length=100, blank=True,
                                 help_text="Demande, commande ou bordereau associé.")
    date = models.DateTimeField("date", default=timezone.now, db_index=True)
    utilisateur = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True,
                                    on_delete=models.SET_NULL, verbose_name="agent")

    # -- À qui, et sur quelle pièce ----------------------------------------
    # « Sortie de matériel » sans destinataire ne dit rien. Deux champs plutôt
    # qu'un : le partenaire quand il est connu de la base, le texte libre pour
    # un service interne ou un agent de passage, qui n'ont pas de fiche.
    beneficiaire = models.ForeignKey(
        Partenaire, null=True, blank=True, on_delete=models.SET_NULL,
        related_name="mouvements_recus", verbose_name="bénéficiaire")
    destination = models.CharField(
        "destination", max_length=200, blank=True,
        help_text="Service, projet ou personne qui reçoit, quand ce n'est pas "
                  "un partenaire enregistré.")
    etape = models.ForeignKey(
        "semences.EtapeMultiplication", null=True, blank=True, on_delete=models.SET_NULL,
        related_name="mouvements", verbose_name="étape de multiplication")
    # Solde du lot juste après le mouvement. Recopié et non recalculé : c'est
    # ce qui permet de repérer une quantité modifiée en dehors du journal — si
    # le solde d'une ligne ne correspond pas à celui de la ligne précédente
    # plus ou moins la quantité, quelqu'un a touché au stock autrement.
    solde_apres = models.DecimalField("solde après mouvement", max_digits=12,
                                      decimal_places=2, null=True, blank=True)

    class Meta:
        verbose_name = "mouvement"
        verbose_name_plural = "mouvements"
        ordering = ["-date"]
        indexes = [models.Index(fields=["utilisateur", "-date"]),
                   models.Index(fields=["type", "-date"])]

    def __str__(self):
        return f"{self.get_type_display()} · {self.lot} · {self.quantite}"

    @property
    def justifie(self):
        """Une sortie est justifiée si l'on sait pour qui et sur quelle pièce.

        C'est le critère du filtre « sorties non justifiées » : les lignes qui
        ne permettraient pas, six mois plus tard, de dire où est passée la
        semence.
        """
        if self.type != self.Type.SORTIE:
            return True
        return bool(self.reference or self.beneficiaire_id or self.destination)


class TestViabilite(ModeleHorodate):
    """Test de germination. Met à jour le lot pour que l'alerte soit immédiate."""
    lot = models.ForeignKey(Lot, on_delete=models.CASCADE,
                            related_name="tests", verbose_name="lot")
    date = models.DateField("date du test", default=timezone.localdate)
    taux_germination = models.PositiveSmallIntegerField(
        "taux de germination (%)", validators=[MaxValueValidator(100)])
    nb_graines_testees = models.PositiveIntegerField("graines testées", null=True, blank=True)
    humidite = models.DecimalField("humidité (%)", max_digits=5, decimal_places=2,
                                   null=True, blank=True)
    methode = models.CharField("méthode", max_length=150, blank=True)
    operateur = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True,
                                  on_delete=models.SET_NULL, verbose_name="opérateur")

    class Meta:
        verbose_name = "test de viabilité"
        verbose_name_plural = "tests de viabilité"
        ordering = ["-date"]

    def __str__(self):
        return f"{self.lot} · {self.date:%d/%m/%Y} · {self.taux_germination} %"

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        dernier = self.lot.tests.order_by("-date", "-pk").first()
        if dernier:
            Lot.objects.filter(pk=self.lot_id).update(
                dernier_taux=dernier.taux_germination, date_dernier_test=dernier.date)


class Regeneration(ModeleHorodate):
    """Campagne de régénération ou de multiplication, du semis au lot produit."""

    class Statut(models.TextChoices):
        PLANIFIEE = "PLANIFIEE", "Planifiée"
        EN_COURS = "EN_COURS", "En cours"
        TERMINEE = "TERMINEE", "Terminée"
        ECHEC = "ECHEC", "Échec"

    lot_source = models.ForeignKey(Lot, on_delete=models.PROTECT,
                                   related_name="regenerations", verbose_name="lot source")
    campagne = models.CharField("campagne", max_length=50, help_text="Ex. 2026-2027")
    parcelle = models.ForeignKey(Emplacement, null=True, blank=True, on_delete=models.SET_NULL,
                                 related_name="regenerations", verbose_name="parcelle ou bassin")
    date_semis = models.DateField("date de semis", null=True, blank=True)
    date_recolte = models.DateField("date de récolte", null=True, blank=True)
    quantite_recoltee = models.DecimalField("quantité récoltée", max_digits=12,
                                            decimal_places=2, null=True, blank=True)
    lot_produit = models.OneToOneField(Lot, null=True, blank=True, on_delete=models.SET_NULL,
                                       related_name="issu_de", verbose_name="lot produit")
    statut = models.CharField("statut", max_length=15, choices=Statut.choices,
                              default=Statut.PLANIFIEE)
    responsable = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True,
                                    on_delete=models.SET_NULL, verbose_name="responsable")
    remarques = models.TextField("observations", blank=True)

    class Meta:
        verbose_name = "régénération"
        verbose_name_plural = "régénérations"
        ordering = ["-campagne", "-date_semis"]

    def __str__(self):
        return f"{self.lot_source} · campagne {self.campagne}"

    def clean(self):
        if self.date_semis and self.date_recolte and self.date_recolte < self.date_semis:
            raise ValidationError(
                {"date_recolte": "La récolte ne peut pas précéder le semis."})


class Observation(ModeleHorodate):
    """Valeur d'un descripteur pour une accession (caractérisation et évaluation)."""
    accession = models.ForeignKey(Accession, on_delete=models.CASCADE,
                                  related_name="observations", verbose_name="accession")
    descripteur = models.ForeignKey(Descripteur, on_delete=models.PROTECT,
                                    related_name="observations", verbose_name="descripteur")
    valeur = models.CharField("valeur", max_length=255)
    date = models.DateField("date", null=True, blank=True)
    campagne = models.CharField("campagne", max_length=50, blank=True)
    operateur = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True,
                                  on_delete=models.SET_NULL, verbose_name="opérateur")

    class Meta:
        verbose_name = "observation"
        verbose_name_plural = "observations"
        ordering = ["accession", "descripteur__ordre"]
        constraints = [models.UniqueConstraint(
            fields=["accession", "descripteur", "campagne"], name="observation_unique")]

    def __str__(self):
        return f"{self.accession.numero} · {self.descripteur.libelle} = {self.valeur}"
