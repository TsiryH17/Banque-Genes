"""Semences : demandes, multiplication, parcelles, suivi de culture.

Ce module répond à une question que la conservation ne pose pas. La chambre
froide garde quelques kilos par variété ; un projet, lui, commande dix tonnes
pour une campagne. Entre les deux il y a deux récoltes, des champs, des
producteurs, un calendrier — et des cyclones.

Trois rangs de semence, dans l'ordre réglementaire :

    pré-base (G0)   petites quantités issues de la collection
    base (G1)        première récolte, semée à son tour
    certifiée (G2)   le produit livré au demandeur

Un rang se franchit en semant le précédent : trois rangs, deux cultures. Le
plan se calcule donc à rebours de l'objectif, et non vers l'avant depuis le
stock : c'est la commande qui dicte la surface à semer, pas l'inverse.
"""
from datetime import date
from decimal import Decimal, ROUND_CEILING, ROUND_HALF_UP

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone

from apps.conservation.models import Accession, Lot
from apps.core.models import ModeleHorodate
from apps.referentiels.models import (Filiere, NiveauAdministratif, Partenaire,
                                      Site, Taxon, Zone)
from apps.semences import geo

KG = Decimal("0.01")
HA = Decimal("0.0001")


def arrondi_sup(valeur, pas=KG):
    """Arrondi au pas supérieur : on ne sème jamais moins que le besoin."""
    return Decimal(valeur).quantize(pas, rounding=ROUND_CEILING)


class Generation(models.TextChoices):
    """Rangs de la filière semencière, du plus rare au plus abondant."""
    PRE_BASE = "PRE_BASE", "Pré-base (G0)"
    BASE = "BASE", "Base (G1)"
    CERTIFIEE = "CERTIFIEE", "Certifiée (G2)"
    COMMERCIALE = "COMMERCIALE", "Tout-venant commercial (R2)"


class BaremeMultiplication(ModeleHorodate):
    """Ce qu'une variété rend quand on la multiplie.

    Deux portées : un barème par taxon sert de valeur par défaut à l'espèce,
    un barème par accession le remplace pour une variété qui se comporte
    autrement. Le barème le plus précis gagne.

    Le taux de multiplication n'est pas saisi : il se déduit du rendement et
    de la dose de semis. Saisir les trois, c'est se garantir qu'un jour les
    trois se contrediront.
    """
    accession = models.ForeignKey(Accession, null=True, blank=True,
                                  on_delete=models.CASCADE, related_name="baremes",
                                  verbose_name="accession")
    taxon = models.ForeignKey(Taxon, null=True, blank=True, on_delete=models.CASCADE,
                              related_name="baremes", verbose_name="taxon")
    dose_semis_kg_ha = models.DecimalField(
        "dose de semis (kg/ha)", max_digits=8, decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))])
    rendement_kg_ha = models.DecimalField(
        "rendement en semence (kg/ha)", max_digits=10, decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
        help_text="Rendement en semence utilisable, pas en grain tout-venant.")
    taux_perte_pourcent = models.DecimalField(
        "pertes au conditionnement (%)", max_digits=5, decimal_places=2,
        default=Decimal("15"),
        validators=[MinValueValidator(Decimal("0")), MaxValueValidator(Decimal("95"))],
        help_text="Tri, séchage, refus au contrôle de germination.")
    duree_cycle_jours = models.PositiveSmallIntegerField(
        "durée du cycle (jours)", default=120,
        help_text="Du semis à la récolte, pour poser le calendrier.")
    remarques = models.TextField("observations", blank=True)

    class Meta:
        verbose_name = "barème de multiplication"
        verbose_name_plural = "barèmes de multiplication"
        ordering = ["taxon__genre", "accession__numero"]
        constraints = [
            models.UniqueConstraint(fields=["accession"], name="bareme_unique_par_accession",
                                    condition=models.Q(accession__isnull=False)),
            models.UniqueConstraint(fields=["taxon"], name="bareme_unique_par_taxon",
                                    condition=models.Q(accession__isnull=True,
                                                       taxon__isnull=False)),
        ]

    def __str__(self):
        cible = self.accession.numero if self.accession else (self.taxon or "—")
        return f"Barème {cible} · ×{self.facteur}"

    def clean(self):
        if not self.accession_id and not self.taxon_id:
            raise ValidationError(
                "Un barème porte sur une accession ou sur un taxon : renseignez l'un des deux.")
        taxon = self.taxon if self.taxon_id else (
            self.accession.taxon if self.accession_id else None)
        if taxon and taxon.filiere == Filiere.RENTE:
            raise ValidationError(
                f"{taxon.nom_commun} est une culture de rente : elle ne se "
                "multiplie pas par rangs de semence. Sa récolte se suit depuis "
                "l'écran « Cultures de rente ».")
        if self.rendement_kg_ha and self.dose_semis_kg_ha:
            if self.rendement_kg_ha <= self.dose_semis_kg_ha:
                raise ValidationError({"rendement_kg_ha": (
                    "Le rendement doit dépasser la dose de semis, sinon multiplier "
                    "fait perdre de la semence.")})

    @property
    def facteur(self):
        """Combien de kilos sort un kilo semé, pertes déduites."""
        brut = self.rendement_kg_ha / self.dose_semis_kg_ha
        net = brut * (Decimal("100") - self.taux_perte_pourcent) / Decimal("100")
        return net.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    @classmethod
    def pour(cls, accession):
        """Barème applicable à une accession : le sien, sinon celui du taxon."""
        propre = cls.objects.filter(accession=accession).first()
        if propre:
            return propre
        return cls.objects.filter(accession__isnull=True,
                                  taxon_id=accession.taxon_id).first()


class DemandeSemence(ModeleHorodate):
    """Besoin exprimé par un projet, une coopérative ou une direction.

    Le demandeur n'est pas forcément un client de la boutique : une direction
    régionale du FOFIFA, un programme de la FAO ou une commune passent par ici
    sans jamais payer en ligne.
    """

    class Statut(models.TextChoices):
        RECUE = "RECUE", "Reçue"
        ETUDE = "ETUDE", "À l'étude"
        PLANIFIEE = "PLANIFIEE", "Planifiée"
        EN_COURS = "EN_COURS", "Multiplication en cours"
        LIVREE = "LIVREE", "Livrée"
        PARTIELLE = "PARTIELLE", "Livrée partiellement"
        REFUSEE = "REFUSEE", "Refusée"
        ABANDONNEE = "ABANDONNEE", "Abandonnée"

    class Priorite(models.TextChoices):
        NORMALE = "NORMALE", "Normale"
        HAUTE = "HAUTE", "Haute"
        STRATEGIQUE = "STRATEGIQUE", "Stratégique"

    numero = models.CharField("numéro", max_length=20, unique=True, blank=True)
    demandeur = models.CharField("demandeur", max_length=200)
    organisme = models.CharField("organisme", max_length=200, blank=True)
    telephone = models.CharField("téléphone", max_length=30, blank=True)
    courriel = models.EmailField("courriel", blank=True)

    accession = models.ForeignKey(Accession, on_delete=models.PROTECT,
                                  related_name="demandes_semence",
                                  verbose_name="variété demandée")
    quantite_kg = models.DecimalField(
        "quantité demandée (kg)", max_digits=12, decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))])
    campagne = models.CharField("campagne visée", max_length=20,
                               help_text="Ex. 2027 ou 2027-2028.")
    date_livraison_souhaitee = models.DateField("livraison souhaitée le",
                                                null=True, blank=True)
    site = models.ForeignKey(Site, null=True, blank=True, on_delete=models.SET_NULL,
                             related_name="demandes_semence",
                             verbose_name="site qui porte la demande")
    priorite = models.CharField("priorité", max_length=15, choices=Priorite.choices,
                                default=Priorite.NORMALE)
    statut = models.CharField("statut", max_length=15, choices=Statut.choices,
                              default=Statut.RECUE, db_index=True)
    quantite_livree_kg = models.DecimalField(
        "quantité livrée (kg)", max_digits=12, decimal_places=2, default=Decimal("0"))
    remarques = models.TextField("observations", blank=True)

    class Meta:
        verbose_name = "demande de semence"
        verbose_name_plural = "demandes de semence"
        ordering = ["-cree_le"]
        indexes = [models.Index(fields=["campagne", "statut"])]

    def __str__(self):
        return f"{self.numero} · {self.quantite_kg} kg {self.accession.numero}"

    def save(self, *args, **kwargs):
        if not self.numero:
            self.numero = self._numero_suivant(self.campagne)
        super().save(*args, **kwargs)

    @staticmethod
    def _numero_suivant(campagne):
        annee = (campagne or "").strip()[:4] or str(timezone.localdate().year)
        prefixe = f"DS-{annee}-"
        derniere = (DemandeSemence.objects.filter(numero__startswith=prefixe)
                    .order_by("-numero").values_list("numero", flat=True).first())
        rang = int(derniere.rsplit("-", 1)[1]) + 1 if derniere else 1
        return f"{prefixe}{rang:05d}"

    @property
    def reste_a_livrer_kg(self):
        return max(Decimal("0"), self.quantite_kg - self.quantite_livree_kg)


class PlanMultiplication(ModeleHorodate):
    """Chemin calculé entre la collection et la quantité commandée."""

    class Statut(models.TextChoices):
        BROUILLON = "BROUILLON", "Brouillon (recalculable)"
        VALIDE = "VALIDE", "Validé"
        EN_COURS = "EN_COURS", "En cours"
        TERMINE = "TERMINE", "Terminé"
        ABANDONNE = "ABANDONNE", "Abandonné"

    numero = models.CharField("numéro", max_length=20, unique=True, blank=True)
    demande = models.OneToOneField(DemandeSemence, null=True, blank=True,
                                   on_delete=models.CASCADE, related_name="plan",
                                   verbose_name="demande à satisfaire")
    accession = models.ForeignKey(Accession, on_delete=models.PROTECT,
                                  related_name="plans_multiplication",
                                  verbose_name="variété")
    objectif_kg = models.DecimalField(
        "objectif (kg)", max_digits=12, decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))])
    campagne = models.CharField("campagne", max_length=20)
    date_livraison = models.DateField("à livrer le", null=True, blank=True)
    facteur_retenu = models.DecimalField(
        "taux de multiplication retenu", max_digits=8, decimal_places=2,
        null=True, blank=True,
        help_text="Recopié du barème au moment du calcul : le plan ne doit pas "
                  "changer tout seul quand un chercheur corrige le barème.")
    statut = models.CharField("statut", max_length=15, choices=Statut.choices,
                              default=Statut.BROUILLON, db_index=True)
    responsable = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True,
                                    on_delete=models.SET_NULL, related_name="plans_semence",
                                    verbose_name="responsable")
    remarques = models.TextField("observations", blank=True)

    class Meta:
        verbose_name = "plan de multiplication"
        verbose_name_plural = "plans de multiplication"
        ordering = ["-cree_le"]

    def __str__(self):
        return f"{self.numero} · {self.objectif_kg} kg {self.accession.numero}"

    def save(self, *args, **kwargs):
        if not self.numero:
            self.numero = self._numero_suivant(self.campagne)
        super().save(*args, **kwargs)

    @staticmethod
    def _numero_suivant(campagne):
        annee = (campagne or "").strip()[:4] or str(timezone.localdate().year)
        prefixe = f"PM-{annee}-"
        derniere = (PlanMultiplication.objects.filter(numero__startswith=prefixe)
                    .order_by("-numero").values_list("numero", flat=True).first())
        rang = int(derniere.rsplit("-", 1)[1]) + 1 if derniere else 1
        return f"{prefixe}{rang:05d}"

    @property
    def modifiable(self):
        """Un plan dont la première parcelle est semée ne se recalcule plus."""
        return self.statut == self.Statut.BROUILLON

    @property
    def besoin_pre_base_kg(self):
        premiere = self.etapes.order_by("rang").first()
        return premiere.quantite_semee_kg if premiere else None

    @property
    def surface_totale_ha(self):
        return sum((etape.surface_ha or Decimal("0") for etape in self.etapes.all()),
                   Decimal("0"))


class EtapeMultiplication(ModeleHorodate):
    """Une culture : on sème un rang, on récolte le suivant."""

    class Statut(models.TextChoices):
        A_PLANIFIER = "A_PLANIFIER", "À planifier"
        PRETE = "PRETE", "Parcelle et semence réservées"
        SEMEE = "SEMEE", "Semée"
        EN_CULTURE = "EN_CULTURE", "En culture"
        RECOLTEE = "RECOLTEE", "Récoltée"
        ECHEC = "ECHEC", "Échec"

    plan = models.ForeignKey(PlanMultiplication, on_delete=models.CASCADE,
                             related_name="etapes", verbose_name="plan")
    rang = models.PositiveSmallIntegerField("rang", default=1)
    generation_semee = models.CharField("génération semée", max_length=15,
                                        choices=Generation.choices)
    generation_produite = models.CharField("génération produite", max_length=15,
                                           choices=Generation.choices)

    quantite_semee_kg = models.DecimalField("quantité à semer (kg)", max_digits=12,
                                            decimal_places=2)
    quantite_attendue_kg = models.DecimalField("récolte attendue (kg)", max_digits=12,
                                               decimal_places=2)
    surface_ha = models.DecimalField("surface (ha)", max_digits=10, decimal_places=4)

    date_semis_prevue = models.DateField("semis prévu le", null=True, blank=True)
    date_recolte_prevue = models.DateField("récolte prévue le", null=True, blank=True)
    date_semis_reelle = models.DateField("semis réalisé le", null=True, blank=True)
    date_recolte_reelle = models.DateField("récolte réalisée le", null=True, blank=True)
    quantite_recoltee_kg = models.DecimalField("récolte réelle (kg)", max_digits=12,
                                               decimal_places=2, null=True, blank=True)

    parcelle = models.ForeignKey("Parcelle", null=True, blank=True, on_delete=models.SET_NULL,
                                 related_name="etapes", verbose_name="parcelle")
    multiplicateur = models.ForeignKey(
        Partenaire, null=True, blank=True, on_delete=models.SET_NULL,
        related_name="etapes_multiplication", verbose_name="multiplicateur")
    lot_source = models.ForeignKey(Lot, null=True, blank=True, on_delete=models.SET_NULL,
                                   related_name="etapes_semees",
                                   verbose_name="lot qui fournit la semence")
    lot_produit = models.ForeignKey(Lot, null=True, blank=True, on_delete=models.SET_NULL,
                                    related_name="etapes_produites",
                                    verbose_name="lot issu de la récolte")
    statut = models.CharField("statut", max_length=15, choices=Statut.choices,
                              default=Statut.A_PLANIFIER, db_index=True)
    remarques = models.TextField("observations", blank=True)

    class Meta:
        verbose_name = "étape de multiplication"
        verbose_name_plural = "étapes de multiplication"
        ordering = ["plan", "rang"]
        constraints = [models.UniqueConstraint(fields=["plan", "rang"],
                                               name="etape_unique_par_rang")]

    def __str__(self):
        return (f"{self.plan.numero} · rang {self.rang} · "
                f"{self.get_generation_semee_display()} → "
                f"{self.get_generation_produite_display()}")

    def clean(self):
        for debut, fin, champ in [
            (self.date_semis_prevue, self.date_recolte_prevue, "date_recolte_prevue"),
            (self.date_semis_reelle, self.date_recolte_reelle, "date_recolte_reelle"),
        ]:
            if debut and fin and fin < debut:
                raise ValidationError({champ: "La récolte ne peut pas précéder le semis."})
        if self.parcelle_id and self.surface_ha and self.parcelle.surface_ha:
            if self.surface_ha > self.parcelle.surface_ha:
                raise ValidationError({"parcelle": (
                    f"La parcelle fait {self.parcelle.surface_ha} ha, l'étape en "
                    f"demande {self.surface_ha}. Choisissez une parcelle plus "
                    "grande ou découpez l'étape.")})

    # -- Projection -----------------------------------------------------------
    @property
    def perte_signalee_pourcent(self):
        """Pire perte annoncée par un incident encore ouvert sur cette étape.

        On retient le maximum et non la somme : un cyclone qui détruit la
        moitié du champ et une grêle qui en détruit un tiers ne font pas
        83 % de pertes, ils frappent en partie les mêmes pieds.
        """
        pertes = [incident.perte_estimee_pourcent
                  for incident in self.incidents.all()
                  if incident.statut != Incident.Statut.SANS_SUITE
                  and incident.perte_estimee_pourcent]
        return max(pertes) if pertes else Decimal("0")

    @property
    def production_projetee_kg(self):
        """Ce que cette étape va vraiment donner, au mieux de ce qu'on sait.

        Récolte faite : le chiffre réel. Sinon l'attendu, diminué des pertes
        déjà signalées. C'est ce qui permet de voir le déficit en janvier
        plutôt qu'à la livraison.
        """
        if self.quantite_recoltee_kg is not None:
            return self.quantite_recoltee_kg
        if self.statut == self.Statut.ECHEC:
            return Decimal("0")
        perte = self.perte_signalee_pourcent
        if not perte:
            return self.quantite_attendue_kg
        reste = (Decimal("100") - perte) / Decimal("100")
        return (self.quantite_attendue_kg * reste).quantize(KG)

    @property
    def ecart_kg(self):
        if self.quantite_recoltee_kg is None:
            return None
        return self.quantite_recoltee_kg - self.quantite_attendue_kg

    @property
    def en_retard(self):
        """Semis ou récolte dépassés sans que rien n'ait été saisi."""
        aujourdhui = timezone.localdate()
        if (self.date_semis_prevue and not self.date_semis_reelle
                and self.date_semis_prevue < aujourdhui
                and self.statut in (self.Statut.A_PLANIFIER, self.Statut.PRETE)):
            return True
        return bool(self.date_recolte_prevue and self.quantite_recoltee_kg is None
                    and self.date_recolte_prevue < aujourdhui
                    and self.statut in (self.Statut.SEMEE, self.Statut.EN_CULTURE))


class Parcelle(ModeleHorodate):
    """Terrain où se cultive une étape, avec sa position sur le terrain.

    Deux façons de la situer, cumulables : un point et un rayon de tolérance,
    qui suffisent pour vérifier qu'un relevé a bien été fait sur place, ou un
    contour relevé au tour du champ, plus exigeant et plus juste. Quand le
    contour existe, c'est lui qui tranche.
    """

    class Statut(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        REPOS = "REPOS", "En repos"
        LITIGE = "LITIGE", "En litige"
        ABANDONNEE = "ABANDONNEE", "Abandonnée"

    code = models.CharField("code", max_length=30, unique=True)
    nom = models.CharField("nom", max_length=200)
    site = models.ForeignKey(Site, null=True, blank=True, on_delete=models.SET_NULL,
                             related_name="parcelles", verbose_name="station rattachée")
    multiplicateur = models.ForeignKey(
        Partenaire, null=True, blank=True, on_delete=models.SET_NULL,
        related_name="parcelles", verbose_name="exploitant",
        help_text="Producteur ou coopérative qui cultive la parcelle.")
    # Rattachement au découpage officiel. Le texte libre reste, parce que les
    # parcelles saisies avant l'import du BD100 n'ont que lui, et parce qu'un
    # terrain peut se trouver dans un fokontany que la couche ne couvre pas
    # encore. Quand la zone est renseignée, c'est elle qui fait foi et les
    # quatre champs texte sont recopiés depuis elle.
    zone = models.ForeignKey(
        Zone, null=True, blank=True, on_delete=models.SET_NULL,
        related_name="parcelles", verbose_name="zone administrative",
        help_text="Fokontany ou commune du BD100 où se trouve la parcelle.")
    region = models.CharField("région", max_length=100, blank=True)
    district = models.CharField("district", max_length=100, blank=True)
    commune = models.CharField("commune", max_length=100, blank=True)
    fokontany = models.CharField("fokontany", max_length=100, blank=True)
    surface_ha = models.DecimalField("surface (ha)", max_digits=10, decimal_places=4,
                                     validators=[MinValueValidator(Decimal("0.0001"))])
    latitude = models.DecimalField(
        "latitude", max_digits=9, decimal_places=5, null=True, blank=True,
        validators=[MinValueValidator(Decimal("-90")), MaxValueValidator(Decimal("90"))])
    longitude = models.DecimalField(
        "longitude", max_digits=9, decimal_places=5, null=True, blank=True,
        validators=[MinValueValidator(Decimal("-180")), MaxValueValidator(Decimal("180"))])
    contour = models.JSONField(
        "contour", default=list, blank=True,
        help_text="Liste de points [latitude, longitude] relevés au tour du champ.")
    rayon_tolerance_m = models.PositiveIntegerField(
        "rayon de tolérance (m)", default=300,
        help_text="Sans contour, distance au-delà de laquelle un relevé est "
                  "considéré hors parcelle. Un GPS de téléphone se trompe de "
                  "5 à 20 m : descendre sous 50 m produit de fausses alertes.")
    altitude_m = models.PositiveIntegerField("altitude (m)", null=True, blank=True)
    statut = models.CharField("statut", max_length=15, choices=Statut.choices,
                              default=Statut.ACTIVE, db_index=True)
    remarques = models.TextField("observations", blank=True)

    class Meta:
        verbose_name = "parcelle"
        verbose_name_plural = "parcelles"
        ordering = ["code"]

    def __str__(self):
        return f"{self.code} — {self.nom}"

    def clean(self):
        if self.contour and not geo.contour_valide(self.contour):
            raise ValidationError({"contour": (
                "Le contour doit comporter au moins trois points, chacun écrit "
                "[latitude, longitude] avec des valeurs plausibles.")})
        if not self.contour and (self.latitude is None) != (self.longitude is None):
            raise ValidationError(
                "Une position se donne entière : latitude et longitude ensemble.")

    def save(self, *args, **kwargs):
        """La zone commande les libellés, jamais l'inverse.

        Recopier le découpage plutôt que de l'afficher par jointure a une
        raison : un export, une étiquette ou une facture éditée dans deux ans
        doit porter le nom de la commune tel qu'il était au moment de la
        saisie, même si la zone a été renommée ou supprimée depuis.
        """
        if self.zone_id:
            zone = self.zone
            for niveau, champ in [(NiveauAdministratif.REGION, "region"),
                                  (NiveauAdministratif.DISTRICT, "district"),
                                  (NiveauAdministratif.COMMUNE, "commune"),
                                  (NiveauAdministratif.FOKONTANY, "fokontany")]:
                ancetre = zone.ancetre(niveau)
                if ancetre:
                    setattr(self, champ, ancetre.nom)
        super().save(*args, **kwargs)

    # -- Cohérence avec le découpage officiel --------------------------------
    @property
    def coherente_avec_zone(self):
        """La position déclarée tombe-t-elle dans la zone déclarée ?

        Répond None quand la question ne se pose pas : pas de zone, pas de
        contour de zone, ou pas de position. C'est un contrôle différent de
        « hors parcelle » : celui-ci compare deux déclarations entre elles —
        les coordonnées saisies et la commune cochée — et attrape une faute
        de saisie, là où l'autre compare le terrain à la déclaration.
        """
        from apps.referentiels import bd100

        repere = self.point
        if repere is None or not self.zone_id:
            return None
        anneaux = self.zone.contour
        if not anneaux:
            return None
        return bd100.dans_anneaux(anneaux, repere[0], repere[1])

    @property
    def localisee(self):
        return bool(geo.contour_valide(self.contour)
                    or (self.latitude is not None and self.longitude is not None))

    @property
    def point(self):
        """Position de référence : le centre du contour, sinon le point saisi."""
        centre = geo.centre_du_contour(self.contour)
        if centre:
            return centre
        if self.latitude is None or self.longitude is None:
            return None
        return (float(self.latitude), float(self.longitude))

    def distance_m(self, latitude, longitude):
        repere = self.point
        if repere is None:
            return None
        return geo.distance_m(repere[0], repere[1], latitude, longitude)

    # -- Disponibilité -------------------------------------------------------
    STATUTS_OCCUPANTS = ("A_PLANIFIER", "PRETE", "SEMEE", "EN_CULTURE")

    def occupations(self):
        """Les rangs qui occupent ou occuperont cette parcelle.

        Un rang occupe sa parcelle du semis (réel, sinon prévu) à la récolte
        prévue. Un rang récolté ou en échec la libère. Lit les étapes
        préchargées quand la vue les a préparées.
        """
        resultat = []
        for etape in self.etapes.all():
            if etape.statut not in self.STATUTS_OCCUPANTS:
                continue
            resultat.append({
                "plan": etape.plan_id,
                "plan_numero": getattr(etape.plan, "numero", None),
                "rang": etape.rang,
                "statut": etape.statut,
                "debut": etape.date_semis_reelle or etape.date_semis_prevue,
                "fin": etape.date_recolte_reelle or etape.date_recolte_prevue,
                "en_culture": etape.statut in ("SEMEE", "EN_CULTURE"),
            })
        resultat.sort(key=lambda o: (o["debut"] is None, o["debut"] or date.max))
        return resultat

    def disponibilite(self, jour=None):
        """Peut-on semer sur cette parcelle aujourd'hui, et jusqu'à quand ?

        Quatre réponses :
        - INDISPONIBLE : en repos, en litige ou abandonnée ;
        - OCCUPEE : une culture y est en place, ou un rang y est prévu
          aujourd'hui ; libre à nouveau après `jusqu_au` ;
        - RESERVEE : libre aujourd'hui, mais un rang y est prévu à partir de
          `a_partir_du` ;
        - LIBRE : rien de prévu.

        Un rang réservé sans date (plan sans livraison fixée) compte comme
        une occupation dès maintenant : on ne sait pas quand il commencera,
        promettre la parcelle à un autre serait un pari.
        """
        jour = jour or date.today()
        if self.statut != self.Statut.ACTIVE:
            return {"code": "INDISPONIBLE",
                    "libelle": self.get_statut_display().lower(),
                    "jusqu_au": None, "a_partir_du": None, "occupations": []}
        occupations = self.occupations()
        en_cours = [o for o in occupations
                    if o["en_culture"] or o["debut"] is None
                    or (o["debut"] <= jour and (o["fin"] is None or o["fin"] >= jour))]
        if en_cours:
            fins = [o["fin"] for o in en_cours]
            fin = None if any(f is None for f in fins) else max(fins)
            numero = en_cours[0]["plan_numero"]
            return {"code": "OCCUPEE",
                    "libelle": (f"occupée jusqu'au {fin:%d/%m/%Y}" if fin
                                else "occupée, fin non fixée")
                               + (f" ({numero})" if numero else ""),
                    "jusqu_au": fin, "a_partir_du": None, "occupations": occupations}
        a_venir = [o for o in occupations if o["debut"] and o["debut"] > jour]
        if a_venir:
            debut = min(o["debut"] for o in a_venir)
            return {"code": "RESERVEE",
                    "libelle": f"libre jusqu'au {debut:%d/%m/%Y}, réservée ensuite",
                    "jusqu_au": None, "a_partir_du": debut, "occupations": occupations}
        return {"code": "LIBRE", "libelle": "libre", "jusqu_au": None,
                "a_partir_du": None, "occupations": occupations}

    def contient(self, latitude, longitude):
        """Le point est-il sur la parcelle ?

        Renvoie None quand la parcelle n'a pas été localisée : on ne peut
        alors ni confirmer ni accuser, et une alerte signalera le manque.
        """
        if geo.contour_valide(self.contour):
            return geo.dans_contour(self.contour, latitude, longitude)
        distance = self.distance_m(latitude, longitude)
        if distance is None:
            return None
        return distance <= self.rayon_tolerance_m


class ReleveTerrain(ModeleHorodate):
    """Passage sur la parcelle, horodaté et géolocalisé.

    C'est la pièce qui répond à « est-ce bien cultivé là où c'est déclaré ? ».
    La position vient du téléphone de l'agent au moment du relevé ; elle n'est
    pas saisie à la main, et l'écart à la parcelle est calculé ici, une fois,
    puis conservé : recalculé plus tard, il changerait si quelqu'un corrigeait
    le contour, et le contrôle perdrait sa valeur de preuve.
    """

    class Stade(models.TextChoices):
        PREPARATION = "PREPARATION", "Préparation du sol"
        SEMIS = "SEMIS", "Semis"
        LEVEE = "LEVEE", "Levée"
        VEGETATIF = "VEGETATIF", "Développement végétatif"
        FLORAISON = "FLORAISON", "Floraison"
        MATURITE = "MATURITE", "Maturité"
        RECOLTE = "RECOLTE", "Récolte"
        APRES_RECOLTE = "APRES_RECOLTE", "Après récolte"

    etape = models.ForeignKey(EtapeMultiplication, null=True, blank=True,
                              on_delete=models.CASCADE, related_name="releves",
                              verbose_name="étape suivie")
    parcelle = models.ForeignKey(Parcelle, on_delete=models.CASCADE,
                                 related_name="releves", verbose_name="parcelle")
    date = models.DateTimeField("date du relevé", default=timezone.now, db_index=True)
    latitude = models.DecimalField(
        "latitude relevée", max_digits=9, decimal_places=5,
        validators=[MinValueValidator(Decimal("-90")), MaxValueValidator(Decimal("90"))])
    longitude = models.DecimalField(
        "longitude relevée", max_digits=9, decimal_places=5,
        validators=[MinValueValidator(Decimal("-180")), MaxValueValidator(Decimal("180"))])
    precision_m = models.PositiveIntegerField("précision annoncée (m)", null=True, blank=True)
    stade = models.CharField("stade", max_length=15, choices=Stade.choices,
                             default=Stade.VEGETATIF)
    etat_culture = models.CharField(
        "état de la culture", max_length=20, blank=True,
        help_text="Ex. bon, moyen, mauvais. Laissé libre : les échelles "
                  "diffèrent d'une culture à l'autre.")
    surface_constatee_ha = models.DecimalField(
        "surface constatée (ha)", max_digits=10, decimal_places=4, null=True, blank=True,
        help_text="Ce que l'agent voit sur place, à comparer à la surface prévue.")
    observations = models.TextField("observations", blank=True)
    photo = models.ImageField("photo", upload_to="releves/%Y/%m/", blank=True)
    agent = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True,
                              on_delete=models.SET_NULL, related_name="releves_terrain",
                              verbose_name="agent")

    # Calculés à l'enregistrement, puis figés.
    distance_parcelle_m = models.PositiveIntegerField("écart à la parcelle (m)",
                                                      null=True, blank=True)
    hors_parcelle = models.BooleanField("hors parcelle", default=False, db_index=True)

    class Meta:
        verbose_name = "relevé de terrain"
        verbose_name_plural = "relevés de terrain"
        ordering = ["-date"]
        indexes = [models.Index(fields=["parcelle", "-date"])]

    def __str__(self):
        marque = " · HORS PARCELLE" if self.hors_parcelle else ""
        return f"{self.parcelle.code} · {self.date:%d/%m/%Y %H:%M}{marque}"

    def save(self, *args, **kwargs):
        # Au premier enregistrement seulement : le constat est daté, il ne doit
        # pas changer d'avis parce que quelqu'un a redessiné le contour depuis.
        if self.parcelle_id and self._state.adding:
            self.distance_parcelle_m = self.parcelle.distance_m(self.latitude, self.longitude)
            dedans = self.parcelle.contient(self.latitude, self.longitude)
            # Parcelle non localisée : on ne crie pas au loup, on laisse
            # l'alerte « parcelle sans position » faire son travail.
            self.hors_parcelle = dedans is False
        super().save(*args, **kwargs)


class Incident(ModeleHorodate):
    """Ce qui met la récolte en danger, signalé quand on le voit.

    Déclaré le plus tôt possible et chiffré en pourcentage de perte attendue :
    c'est ce chiffre qui alimente la projection du plan, et qui fait apparaître
    un déficit des mois avant la livraison.
    """

    class Type(models.TextChoices):
        CYCLONE = "CYCLONE", "Cyclone ou vent violent"
        INONDATION = "INONDATION", "Inondation"
        SECHERESSE = "SECHERESSE", "Sécheresse ou manque d'eau"
        GRELE = "GRELE", "Grêle"
        VOL = "VOL", "Vol de récolte ou de semence"
        DIVAGATION = "DIVAGATION", "Dégâts de bétail en divagation"
        MALADIE = "MALADIE", "Maladie"
        RAVAGEUR = "RAVAGEUR", "Ravageur (criquets, rats, oiseaux…)"
        MANQUE_INTRANTS = "MANQUE_INTRANTS", "Manque d'engrais ou de semence"
        MANQUE_MATERIEL = "MANQUE_MATERIEL", "Manque de matériel ou de main-d'œuvre"
        HORS_PARCELLE = "HORS_PARCELLE", "Culture hors de la parcelle déclarée"
        RETARD = "RETARD", "Retard de calendrier"
        QUALITE = "QUALITE", "Semence refusée au contrôle"
        AUTRE = "AUTRE", "Autre"

    class Gravite(models.TextChoices):
        FAIBLE = "FAIBLE", "Faible"
        MOYENNE = "MOYENNE", "Moyenne"
        GRAVE = "GRAVE", "Grave"
        CRITIQUE = "CRITIQUE", "Critique — objectif menacé"

    class Statut(models.TextChoices):
        SIGNALE = "SIGNALE", "Signalé"
        EN_TRAITEMENT = "EN_TRAITEMENT", "En traitement"
        RESOLU = "RESOLU", "Résolu"
        SANS_SUITE = "SANS_SUITE", "Sans suite (non confirmé)"

    etape = models.ForeignKey(EtapeMultiplication, null=True, blank=True,
                              on_delete=models.CASCADE, related_name="incidents",
                              verbose_name="étape touchée")
    parcelle = models.ForeignKey(Parcelle, null=True, blank=True, on_delete=models.SET_NULL,
                                 related_name="incidents", verbose_name="parcelle")
    type = models.CharField("type", max_length=20, choices=Type.choices)
    gravite = models.CharField("gravité", max_length=10, choices=Gravite.choices,
                               default=Gravite.MOYENNE)
    date = models.DateField("date du constat", default=timezone.localdate)
    perte_estimee_pourcent = models.DecimalField(
        "perte estimée (%)", max_digits=5, decimal_places=2, default=Decimal("0"),
        validators=[MinValueValidator(Decimal("0")), MaxValueValidator(Decimal("100"))])
    description = models.TextField("description")
    latitude = models.DecimalField("latitude", max_digits=9, decimal_places=5,
                                   null=True, blank=True)
    longitude = models.DecimalField("longitude", max_digits=9, decimal_places=5,
                                    null=True, blank=True)
    photo = models.ImageField("photo", upload_to="incidents/%Y/%m/", blank=True)
    statut = models.CharField("statut", max_length=15, choices=Statut.choices,
                              default=Statut.SIGNALE, db_index=True)
    action_corrective = models.TextField("action corrective", blank=True)
    date_resolution = models.DateField("résolu le", null=True, blank=True)
    signale_par = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True,
                                    on_delete=models.SET_NULL, related_name="incidents_signales",
                                    verbose_name="signalé par")

    class Meta:
        verbose_name = "incident"
        verbose_name_plural = "incidents"
        ordering = ["-date", "-cree_le"]
        indexes = [models.Index(fields=["statut", "gravite"])]

    def __str__(self):
        return f"{self.get_type_display()} · {self.date:%d/%m/%Y}"

    def clean(self):
        if not self.etape_id and not self.parcelle_id:
            raise ValidationError(
                "Rattachez l'incident à une étape de multiplication ou à une parcelle.")
        if self.statut == self.Statut.RESOLU and not self.action_corrective:
            raise ValidationError({"action_corrective": (
                "Un incident résolu dit comment il l'a été : sans cela, la "
                "prochaine campagne refera la même erreur.")})

    @property
    def ouvert(self):
        return self.statut in (self.Statut.SIGNALE, self.Statut.EN_TRAITEMENT)
