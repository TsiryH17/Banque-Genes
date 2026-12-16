"""Demandes de matériel génétique adressées au service des semences.

Trois régimes cohabitent (section 8 du cahier des charges) : le Traité
international et son accord type (SMTA), l'accès et partage des avantages
(APA), et les transferts internes au FOFIFA.
"""
from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models, transaction
from django.utils import timezone

from apps.conservation.models import Accession, Lot
from apps.core.models import ModeleHorodate
from apps.referentiels.models import Partenaire


class Demande(ModeleHorodate):
    """Demande déposée par un chercheur, un sélectionneur ou une institution."""

    class Statut(models.TextChoices):
        DEPOSEE = "DEPOSEE", "Déposée"
        EN_EXAMEN = "EN_EXAMEN", "En examen"
        ACCEPTEE = "ACCEPTEE", "Acceptée"
        REFUSEE = "REFUSEE", "Refusée"
        EXPEDIEE = "EXPEDIEE", "Expédiée"

    class Accord(models.TextChoices):
        SMTA = "SMTA", "Accord type du Traité international (SMTA)"
        APA = "APA", "Accès et partage des avantages (APA)"
        INTERNE = "INTERNE", "Transfert interne au FOFIFA"

    reference = models.CharField("référence", max_length=20, unique=True, blank=True)
    demandeur = models.ForeignKey(Partenaire, null=True, blank=True, on_delete=models.SET_NULL,
                                  related_name="demandes", verbose_name="demandeur")
    nom_demandeur = models.CharField("nom du demandeur", max_length=200)
    institution = models.CharField("institution", max_length=200, blank=True)
    pays = models.CharField("pays", max_length=100, default="Madagascar")
    courriel = models.EmailField("courriel")
    objet = models.TextField("objet de la demande",
                             help_text="Travaux prévus sur le matériel demandé.")
    usage_commercial = models.BooleanField("usage commercial envisagé", default=False)

    statut = models.CharField("statut", max_length=15, choices=Statut.choices,
                              default=Statut.DEPOSEE, db_index=True)
    type_accord = models.CharField("type d'accord", max_length=10, choices=Accord.choices,
                                   blank=True)
    numero_accord = models.CharField("numéro de l'accord", max_length=40, blank=True)
    date_depot = models.DateTimeField("date de dépôt", default=timezone.now)
    date_decision = models.DateTimeField("date de la décision", null=True, blank=True)
    decideur = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True,
                                 on_delete=models.SET_NULL, related_name="demandes_traitees",
                                 verbose_name="décidé par")
    motif_decision = models.TextField("motif de la décision", blank=True)
    date_expedition = models.DateField("date d'expédition", null=True, blank=True)
    bordereau = models.CharField("n° de bordereau d'envoi", max_length=60, blank=True)

    class Meta:
        verbose_name = "demande de germoplasme"
        verbose_name_plural = "demandes de germoplasme"
        ordering = ["-date_depot"]

    def __str__(self):
        return f"{self.reference} — {self.nom_demandeur}"

    def save(self, *args, **kwargs):
        if not self.reference:
            self.reference = self._reference_suivante()
        super().save(*args, **kwargs)

    @staticmethod
    def _reference_suivante():
        annee = timezone.localdate().year
        prefixe = f"DG-{annee}-"
        derniere = (Demande.objects.filter(reference__startswith=prefixe)
                    .order_by("-reference").values_list("reference", flat=True).first())
        rang = int(derniere.rsplit("-", 1)[1]) + 1 if derniere else 1
        return f"{prefixe}{rang:04d}"

    # -- Régime applicable ----------------------------------------------------
    def accord_requis(self):
        """Détermine le régime d'après le matériel demandé et l'usage déclaré.

        Le Traité international ne couvre que les plantes alimentaires et
        fourragères inscrites au système multilatéral. Le reste relève de l'APA.
        """
        accessions = [ligne.accession for ligne in self.lignes.select_related("accession")]
        if not accessions:
            return ""
        if self.usage_commercial or self.pays.strip().lower() != "madagascar":
            if all(accession.sous_smta for accession in accessions):
                return self.Accord.SMTA
            return self.Accord.APA
        if all(accession.sous_smta for accession in accessions):
            return self.Accord.SMTA
        return self.Accord.INTERNE

    # -- Décision -------------------------------------------------------------
    @transaction.atomic
    def accepter(self, utilisateur=None, motif=""):
        """Valide la demande et sort le matériel des lots servis.

        La sortie passe par `Lot.sortir` : un lot bloqué ou insuffisant fait
        échouer la validation entière, rien n'est servi à moitié.
        """
        if self.statut in (self.Statut.ACCEPTEE, self.Statut.EXPEDIEE):
            raise ValidationError("Cette demande a déjà été acceptée.")
        lignes = list(self.lignes.select_related("lot", "accession"))
        if not lignes:
            raise ValidationError("La demande ne porte sur aucune accession.")

        sans_lot = [ligne.accession.numero for ligne in lignes if not ligne.lot]
        if sans_lot:
            raise ValidationError(
                "Choisissez le lot à servir pour : " + ", ".join(sans_lot))

        indisponibles = [
            ligne.accession.numero for ligne in lignes
            if not ligne.accession.disponible_distribution]
        if indisponibles:
            raise ValidationError(
                "Ces accessions ne sont pas déclarées disponibles à la distribution : "
                + ", ".join(indisponibles))

        for ligne in lignes:
            ligne.lot.sortir(
                quantite=ligne.quantite_servie or ligne.quantite_demandee,
                motif=f"Demande {self.reference} — {self.nom_demandeur}",
                utilisateur=utilisateur, reference=self.reference)
            if not ligne.quantite_servie:
                ligne.quantite_servie = ligne.quantite_demandee
                ligne.save(update_fields=["quantite_servie"])

        self.type_accord = self.type_accord or self.accord_requis()
        if not self.numero_accord:
            self.numero_accord = f"{self.type_accord}/{self.reference}"
        self.statut = self.Statut.ACCEPTEE
        self.date_decision = timezone.now()
        self.decideur = utilisateur
        self.motif_decision = motif
        self.save()
        return self

    def refuser(self, utilisateur=None, motif=""):
        if not motif:
            raise ValidationError("Un refus doit être motivé.")
        self.statut = self.Statut.REFUSEE
        self.date_decision = timezone.now()
        self.decideur = utilisateur
        self.motif_decision = motif
        self.save()
        return self

    def expedier(self, bordereau="", date=None):
        if self.statut != self.Statut.ACCEPTEE:
            raise ValidationError("Seule une demande acceptée peut être expédiée.")
        self.statut = self.Statut.EXPEDIEE
        self.bordereau = bordereau
        self.date_expedition = date or timezone.localdate()
        self.save()
        return self


class LigneDemande(models.Model):
    """Une accession demandée, et le lot qui la sert."""
    demande = models.ForeignKey(Demande, on_delete=models.CASCADE,
                                related_name="lignes", verbose_name="demande")
    accession = models.ForeignKey(Accession, on_delete=models.PROTECT,
                                  related_name="lignes_demandees", verbose_name="accession")
    lot = models.ForeignKey(Lot, null=True, blank=True, on_delete=models.PROTECT,
                            related_name="lignes_demandees", verbose_name="lot servi")
    quantite_demandee = models.DecimalField(
        "quantité demandée", max_digits=12, decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))])
    quantite_servie = models.DecimalField("quantité servie", max_digits=12, decimal_places=2,
                                          null=True, blank=True)
    unite = models.CharField("unité", max_length=15, choices=Lot.Unite.choices,
                             default=Lot.Unite.G)

    class Meta:
        verbose_name = "ligne de demande"
        verbose_name_plural = "lignes de demande"
        constraints = [models.UniqueConstraint(fields=["demande", "accession"],
                                               name="ligne_demande_unique")]

    def __str__(self):
        return f"{self.accession.numero} · {self.quantite_demandee} {self.get_unite_display()}"

    def clean(self):
        if self.lot and self.lot.accession_id != self.accession_id:
            raise ValidationError({"lot": "Ce lot n'appartient pas à l'accession demandée."})
        if self.lot and self.lot.usage == Lot.Usage.COMMERCIAL:
            raise ValidationError({"lot": (
                "Le stock commercial sert la boutique, pas les demandes de recherche.")})
