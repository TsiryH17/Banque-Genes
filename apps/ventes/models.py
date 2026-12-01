"""Boutique : produits issus de la recherche, clients, commandes, paiements.

Règle qui gouverne tout le module : un produit ne peut être rattaché qu'à un
lot d'usage « commercial ». Le stock de conservation n'est jamais vendu.
"""
from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models, transaction
from django.utils import timezone

from apps.conservation.models import Accession, Lot
from apps.core.models import Domaine, ModeleHorodate
from apps.referentiels.models import Site


class Produit(ModeleHorodate):
    """Article mis en vente. Son stock vient du lot commercial qui l'alimente."""

    class Categorie(models.TextChoices):
        SEMENCE = "SEMENCE", "Semence"
        PLANT = "PLANT", "Plant ou bouture"
        VITROPLANT = "VITROPLANT", "Vitroplant"
        ANIMAL = "ANIMAL", "Animal vivant ou géniteur"
        ALEVIN = "ALEVIN", "Alevins"
        TRANSFORME = "TRANSFORME", "Produit transformé"
        PRESTATION = "PRESTATION", "Prestation (analyse, formation…)"

    nom = models.CharField("nom du produit", max_length=200)
    categorie = models.CharField("catégorie", max_length=15, choices=Categorie.choices,
                                 default=Categorie.SEMENCE)
    domaine = models.CharField("domaine", max_length=20, choices=Domaine.choices,
                               default=Domaine.VEGETAL, db_index=True)
    description = models.TextField("description", blank=True)

    # Traçabilité génétique : d'où vient ce qui est vendu.
    accession = models.ForeignKey(Accession, null=True, blank=True, on_delete=models.PROTECT,
                                  related_name="produits", verbose_name="accession d'origine")
    lot = models.ForeignKey(Lot, null=True, blank=True, on_delete=models.PROTECT,
                            related_name="produits", verbose_name="lot commercial")

    conditionnement = models.CharField("conditionnement", max_length=100,
                                       help_text="Ex. sac de 5 kg, botte de 50, lot de 100.")
    quantite_par_unite = models.DecimalField(
        "quantité prélevée sur le lot par unité vendue", max_digits=10, decimal_places=2,
        default=Decimal("1"), validators=[MinValueValidator(Decimal("0.01"))],
        help_text="Un sac de 5 kg prélève 5 sur un lot exprimé en kg.")
    prix = models.DecimalField("prix unitaire (Ar)", max_digits=12, decimal_places=2,
                               validators=[MinValueValidator(Decimal("0"))])

    # Vente au poids : le client achète une quantité exacte plutôt qu'un
    # conditionnement entier. Le prix au kilo n'est pas déduit du sac, car
    # peser et ensacher coûte : il se saisit à part.
    vente_au_poids = models.BooleanField(
        "vendu aussi au poids", default=False,
        help_text="Autorise l'achat d'une quantité exacte, en plus du conditionnement.")
    prix_par_kg = models.DecimalField(
        "prix au kilo (Ar)", max_digits=12, decimal_places=2, null=True, blank=True,
        validators=[MinValueValidator(Decimal("0"))],
        help_text="Laissé vide, le prix du conditionnement est ramené au kilo.")
    quantite_min_g = models.PositiveIntegerField(
        "quantité minimale (g)", default=100,
        validators=[MinValueValidator(1)])
    pas_g = models.PositiveIntegerField(
        "pas de pesée (g)", default=50, validators=[MinValueValidator(1)])

    photo = models.ImageField("photo", upload_to="produits/%Y/%m/", blank=True)
    site_retrait = models.ForeignKey(Site, null=True, blank=True, on_delete=models.SET_NULL,
                                     related_name="produits", verbose_name="site de retrait")
    saison = models.CharField("période de disponibilité", max_length=150, blank=True)
    publie = models.BooleanField("publié dans la boutique", default=False)
    precommande = models.BooleanField("vendu en précommande", default=False,
                                      help_text="Commandable même sans stock disponible.")

    class Meta:
        verbose_name = "produit"
        verbose_name_plural = "produits"
        ordering = ["nom"]

    def __str__(self):
        return f"{self.nom} — {self.conditionnement}"

    # -- Règles ---------------------------------------------------------------
    def clean(self):
        if self.lot and self.lot.usage != Lot.Usage.COMMERCIAL:
            raise ValidationError({"lot": (
                "Seul un lot d'usage « commercial » peut alimenter la boutique. "
                "Le stock de conservation ne se vend pas.")})
        if self.lot and self.accession and self.lot.accession_id != self.accession_id:
            raise ValidationError({"lot": "Ce lot n'appartient pas à l'accession indiquée."})
        if self.vente_au_poids and self.lot and self.lot.unite not in (
                Lot.Unite.G, Lot.Unite.KG):
            raise ValidationError({"vente_au_poids": (
                "La vente au poids suppose un lot exprimé en grammes ou en kilos ; "
                f"celui-ci est en {self.lot.get_unite_display()}.")})
        if self.vente_au_poids and self.prix_kilo is None:
            raise ValidationError({"prix_par_kg": (
                "Indiquez un prix au kilo, ou une quantité par unité qui permette "
                "de le calculer.")})
        if self.pas_g and self.quantite_min_g and self.quantite_min_g % self.pas_g:
            raise ValidationError({"quantite_min_g": (
                "La quantité minimale doit être un multiple du pas de pesée.")})
        if self.publie and not self.lot and not self.precommande:
            raise ValidationError({"publie": (
                "Rattachez un lot commercial avant de publier, ou cochez « précommande ».")})

    def save(self, *args, **kwargs):
        # Garde-fou appliqué quel que soit le chemin d'écriture : formulaire,
        # API, import ou script. La règle ne dépend pas de l'interface.
        if self.lot_id and self.lot.usage != Lot.Usage.COMMERCIAL:
            raise ValidationError(
                "Seul un lot d'usage « commercial » peut alimenter la boutique. "
                "Le stock de conservation ne se vend pas.")
        super().save(*args, **kwargs)

    @property
    def stock_disponible(self):
        """Nombre d'unités vendables, converti depuis le lot."""
        if not self.lot:
            return None
        return int(self.lot.quantite // self.quantite_par_unite)

    @property
    def prix_kilo(self):
        """Prix du kilo en vrac. À défaut de tarif propre, celui du sac."""
        if self.prix_par_kg is not None:
            return self.prix_par_kg
        if not self.quantite_par_unite:
            return None
        return (self.prix / self.quantite_par_unite).quantize(Decimal("0.01"))

    def prix_du_poids(self, grammes):
        """Montant dû pour une quantité pesée, arrondi à l'ariary."""
        tarif = self.prix_kilo
        if tarif is None:
            raise ValidationError("Ce produit n'a pas de prix au kilo.")
        return (tarif * Decimal(grammes) / Decimal("1000")).quantize(Decimal("1"))

    @property
    def en_stock(self):
        if self.precommande:
            return True
        return (self.stock_disponible or 0) > 0


class ZoneLivraison(ModeleHorodate):
    """Barème de livraison. Les frais dépendent de la région, pas du panier."""
    nom = models.CharField("nom de la zone", max_length=120, unique=True)
    regions = models.JSONField("régions couvertes", default=list, blank=True,
                               help_text="Liste de noms de régions, pour information.")
    frais = models.DecimalField("frais (Ar)", max_digits=12, decimal_places=2,
                                validators=[MinValueValidator(Decimal("0"))])
    delai_jours = models.PositiveSmallIntegerField("délai indicatif (jours)", default=7)
    active = models.BooleanField("active", default=True)

    class Meta:
        verbose_name = "zone de livraison"
        verbose_name_plural = "zones de livraison"
        ordering = ["frais", "nom"]

    def __str__(self):
        return f"{self.nom} — {self.frais:.0f} Ar"


class Client(ModeleHorodate):
    """Acheteur de la boutique."""

    class Type(models.TextChoices):
        PARTICULIER = "PARTICULIER", "Particulier"
        COOPERATIVE = "COOPERATIVE", "Coopérative"
        ENTREPRISE = "ENTREPRISE", "Entreprise"
        PROJET = "PROJET", "Projet ou ONG"
        ADMINISTRATION = "ADMINISTRATION", "Administration"

    nom = models.CharField("nom ou raison sociale", max_length=200)
    type = models.CharField("type", max_length=15, choices=Type.choices,
                            default=Type.PARTICULIER)
    telephone = models.CharField("téléphone", max_length=30)
    email = models.EmailField("courriel", blank=True)
    region = models.CharField("région", max_length=100, blank=True)
    adresse = models.CharField("adresse", max_length=255, blank=True)
    compte = models.OneToOneField(settings.AUTH_USER_MODEL, null=True, blank=True,
                                  on_delete=models.SET_NULL, related_name="client",
                                  verbose_name="compte associé")

    class Meta:
        verbose_name = "client"
        verbose_name_plural = "clients"
        ordering = ["nom"]

    def __str__(self):
        return f"{self.nom} ({self.get_type_display()})"


class Commande(ModeleHorodate):
    """Du panier au retrait. Le stock n'est décrémenté qu'à la préparation."""

    class Statut(models.TextChoices):
        ATTENTE_PAIEMENT = "ATTENTE_PAIEMENT", "En attente de paiement"
        PAYEE = "PAYEE", "Payée"
        EN_PREPARATION = "EN_PREPARATION", "En préparation"
        PRETE = "PRETE", "Prête"
        RETIREE = "RETIREE", "Retirée ou livrée"
        ANNULEE = "ANNULEE", "Annulée"

    class Retrait(models.TextChoices):
        STATION = "STATION", "Retrait en station"
        LIVRAISON = "LIVRAISON", "Livraison par transporteur"

    numero = models.CharField("numéro", max_length=20, unique=True, blank=True)
    client = models.ForeignKey(Client, on_delete=models.PROTECT,
                               related_name="commandes", verbose_name="client")
    statut = models.CharField("statut", max_length=20, choices=Statut.choices,
                              default=Statut.ATTENTE_PAIEMENT, db_index=True)
    mode_retrait = models.CharField("mode de retrait", max_length=15,
                                    choices=Retrait.choices, default=Retrait.STATION)
    site_retrait = models.ForeignKey(Site, null=True, blank=True, on_delete=models.SET_NULL,
                                     related_name="commandes", verbose_name="site de retrait")
    adresse_livraison = models.CharField("adresse de livraison", max_length=255, blank=True)
    zone_livraison = models.ForeignKey("ZoneLivraison", null=True, blank=True,
                                       on_delete=models.SET_NULL, related_name="commandes",
                                       verbose_name="zone de livraison")
    frais_livraison = models.DecimalField("frais de livraison (Ar)", max_digits=12,
                                          decimal_places=2, default=Decimal("0"))
    date = models.DateTimeField("date", default=timezone.now, db_index=True)
    remarques = models.TextField("observations", blank=True)

    class Meta:
        verbose_name = "commande"
        verbose_name_plural = "commandes"
        ordering = ["-date"]

    def __str__(self):
        return f"{self.numero} — {self.client.nom}"

    def save(self, *args, **kwargs):
        if not self.numero:
            self.numero = self._numero_suivant()
        # Les frais suivent la zone choisie ; un retrait en station n'en a pas.
        if self.mode_retrait == self.Retrait.STATION:
            self.frais_livraison = Decimal("0")
            self.zone_livraison = None
        elif self.zone_livraison_id and not self.frais_livraison:
            self.frais_livraison = self.zone_livraison.frais
        super().save(*args, **kwargs)

    @staticmethod
    def _numero_suivant():
        annee = timezone.localdate().year
        prefixe = f"BC-{annee}-"
        derniere = (Commande.objects.filter(numero__startswith=prefixe)
                    .order_by("-numero").values_list("numero", flat=True).first())
        rang = int(derniere.rsplit("-", 1)[1]) + 1 if derniere else 1
        return f"{prefixe}{rang:05d}"

    # -- Montants -------------------------------------------------------------
    @property
    def sous_total(self):
        return sum((ligne.montant for ligne in self.lignes.all()), Decimal("0"))

    @property
    def total(self):
        return self.sous_total + self.frais_livraison

    @property
    def montant_paye(self):
        return sum((p.montant for p in self.paiements.filter(
            statut=Paiement.Statut.CONFIRME)), Decimal("0"))

    # -- Cycle de vie ---------------------------------------------------------
    def enregistrer_paiement(self, mode, montant, reference="", utilisateur=None):
        if self.statut == self.Statut.ANNULEE:
            raise ValidationError("Cette commande est annulée.")
        paiement = Paiement.objects.create(
            commande=self, mode=mode, montant=Decimal(str(montant)),
            reference=reference, statut=Paiement.Statut.CONFIRME,
            enregistre_par=utilisateur)
        if self.montant_paye >= self.total and self.statut == self.Statut.ATTENTE_PAIEMENT:
            self.statut = self.Statut.PAYEE
            self.save(update_fields=["statut", "modifie_le"])
        return paiement

    def declarer_paiement(self, mode, montant, reference="", numero_payeur="",
                          capture=None):
        """Déclaration faite par le client depuis la boutique : elle attend
        la vérification d'un agent, et ne fait rien avancer toute seule."""
        if self.statut == self.Statut.ANNULEE:
            raise ValidationError("Cette commande est annulée.")
        if self.statut != self.Statut.ATTENTE_PAIEMENT:
            raise ValidationError(
                f"Cette commande est déjà {self.get_statut_display().lower()}.")
        if self.paiements.filter(statut=Paiement.Statut.ATTENTE,
                                 declare_par_client=True).exists():
            raise ValidationError(
                "Une déclaration est déjà en cours de vérification pour cette commande.")
        # La commande a créé un paiement en attente au moment du panier : on le
        # complète plutôt que d'en empiler un second pour le même encaissement.
        paiement = self.paiements.filter(statut=Paiement.Statut.ATTENTE,
                                         declare_par_client=False).first()
        if paiement is None:
            paiement = Paiement(commande=self, statut=Paiement.Statut.ATTENTE)
        paiement.mode = mode
        paiement.montant = Decimal(str(montant))
        paiement.reference = reference
        paiement.numero_payeur = numero_payeur
        paiement.declare_par_client = True
        paiement.date = timezone.now()
        if capture is not None:
            paiement.capture = capture
        paiement.full_clean(exclude=["commande"])
        paiement.save()
        return paiement

    @transaction.atomic
    def preparer(self, utilisateur=None):
        """Sort du stock commercial ce que la commande consomme.

        Refuse tant que la commande n'est pas payée, et refuse si un produit
        n'a plus assez de stock : mieux vaut un refus clair qu'un stock négatif.
        """
        if self.statut not in (self.Statut.PAYEE, self.Statut.EN_PREPARATION):
            raise ValidationError(
                "La commande doit être payée avant d'être préparée "
                f"(statut actuel : {self.get_statut_display()}).")

        lignes = list(self.lignes.select_related("produit__lot"))
        if not lignes:
            raise ValidationError("Cette commande ne contient aucun article.")

        manques = []
        for ligne in lignes:
            produit = ligne.produit
            if not produit.lot:
                manques.append(f"{produit.nom} : aucun lot commercial rattaché.")
                continue
            besoin = ligne.quantite_consommee
            if produit.lot.quantite < besoin:
                manques.append(
                    f"{produit.nom} : {besoin} {produit.lot.get_unite_display()} demandés, "
                    f"{produit.lot.quantite} en stock.")
        if manques:
            raise ValidationError(manques)

        for ligne in lignes:
            ligne.produit.lot.sortir(
                quantite=ligne.quantite_consommee,
                motif=f"Commande {self.numero}",
                utilisateur=utilisateur, reference=self.numero)

        self.statut = self.Statut.EN_PREPARATION
        self.save(update_fields=["statut", "modifie_le"])
        return self

    def marquer(self, statut, utilisateur=None):
        self.statut = statut
        self.save(update_fields=["statut", "modifie_le"])
        return self


class LigneCommande(models.Model):
    """Le prix est recopié à la commande : un changement de tarif ne réécrit
    jamais une commande passée."""
    commande = models.ForeignKey(Commande, on_delete=models.CASCADE,
                                 related_name="lignes", verbose_name="commande")
    produit = models.ForeignKey(Produit, on_delete=models.PROTECT,
                                related_name="lignes", verbose_name="produit")
    quantite = models.PositiveIntegerField("quantité", default=1,
                                           validators=[MinValueValidator(1)])
    au_poids = models.BooleanField(
        "vendu au poids", default=False,
        help_text="La ligne porte alors une quantité pesée, et non des unités.")
    grammes = models.PositiveIntegerField(
        "quantité pesée (g)", default=0,
        help_text="Renseigné seulement pour une ligne vendue au poids.")
    prix_unitaire = models.DecimalField(
        "prix unitaire (Ar)", max_digits=12, decimal_places=2,
        help_text="Prix du conditionnement, ou prix du kilo si la ligne est au poids.")

    class Meta:
        verbose_name = "ligne de commande"
        verbose_name_plural = "lignes de commande"
        # Un même produit peut figurer deux fois : une ligne en sacs, une au
        # poids. Au-delà, on fusionne plutôt que d'empiler les lignes.
        constraints = [models.UniqueConstraint(fields=["commande", "produit", "au_poids"],
                                               name="ligne_unique_par_commande")]

    def __str__(self):
        if self.au_poids:
            return f"{self.grammes} g de {self.produit.nom}"
        return f"{self.quantite} × {self.produit.nom}"

    def clean(self):
        if self.au_poids:
            if not self.produit.vente_au_poids:
                raise ValidationError({"au_poids": (
                    f"{self.produit.nom} n'est pas vendu au poids.")})
            if self.grammes < self.produit.quantite_min_g:
                raise ValidationError({"grammes": (
                    f"Minimum {self.produit.quantite_min_g} g pour ce produit.")})
            if self.produit.pas_g and self.grammes % self.produit.pas_g:
                raise ValidationError({"grammes": (
                    f"La quantité doit être un multiple de {self.produit.pas_g} g.")})
        elif self.grammes:
            raise ValidationError({"grammes": (
                "Une ligne vendue au conditionnement ne porte pas de poids.")})

    def save(self, *args, **kwargs):
        if self.prix_unitaire in (None, ""):
            self.prix_unitaire = (self.produit.prix_kilo if self.au_poids
                                  else self.produit.prix)
        super().save(*args, **kwargs)

    @property
    def montant(self):
        if self.au_poids:
            return (self.prix_unitaire * Decimal(self.grammes)
                    / Decimal("1000")).quantize(Decimal("1"))
        return self.prix_unitaire * self.quantite

    @property
    def quantite_consommee(self):
        """Ce que la ligne prélève sur le lot, dans l'unité du lot."""
        if self.au_poids:
            unite = self.produit.lot.unite if self.produit.lot else Lot.Unite.KG
            poids = Decimal(self.grammes)
            return poids if unite == Lot.Unite.G else poids / Decimal("1000")
        return self.quantite * self.produit.quantite_par_unite


class Paiement(models.Model):
    """Trace d'un encaissement. La plateforme ne stocke aucune donnée bancaire."""

    class Mode(models.TextChoices):
        MVOLA = "MVOLA", "MVola"
        ORANGE = "ORANGE", "Orange Money"
        AIRTEL = "AIRTEL", "Airtel Money"
        VIREMENT = "VIREMENT", "Virement bancaire"
        AU_RETRAIT = "AU_RETRAIT", "Paiement au retrait"

    class Statut(models.TextChoices):
        ATTENTE = "ATTENTE", "En attente de vérification"
        CONFIRME = "CONFIRME", "Confirmé"
        A_CORRIGER = "A_CORRIGER", "À corriger par le client"
        ECHOUE = "ECHOUE", "Refusé"

    commande = models.ForeignKey(Commande, on_delete=models.PROTECT,
                                 related_name="paiements", verbose_name="commande")
    mode = models.CharField("mode", max_length=15, choices=Mode.choices)
    montant = models.DecimalField("montant (Ar)", max_digits=12, decimal_places=2)
    reference = models.CharField("référence de transaction", max_length=100, blank=True)
    statut = models.CharField("statut", max_length=10, choices=Statut.choices,
                              default=Statut.ATTENTE)
    date = models.DateTimeField("date", default=timezone.now)
    enregistre_par = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True,
                                       on_delete=models.SET_NULL, verbose_name="enregistré par",
                                       related_name="paiements_enregistres")

    # Ce que le client déclare lui-même depuis la boutique.
    declare_par_client = models.BooleanField("déclaré par le client", default=False)
    numero_payeur = models.CharField("numéro ayant servi au paiement", max_length=40, blank=True)
    capture = models.ImageField("capture d'écran du transfert",
                                upload_to="paiements/%Y/%m/", blank=True)

    # Ce que l'agent décide ensuite.
    verifie_par = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True,
                                    on_delete=models.SET_NULL, verbose_name="vérifié par",
                                    related_name="paiements_verifies")
    date_verification = models.DateTimeField("date de vérification", null=True, blank=True)
    motif = models.TextField("motif du refus ou de la correction", blank=True)

    class Meta:
        verbose_name = "paiement"
        verbose_name_plural = "paiements"
        ordering = ["-date"]

    def __str__(self):
        return f"{self.commande.numero} · {self.get_mode_display()} · {self.montant} Ar"

    @property
    def ecart(self):
        """Différence entre ce que le client déclare et ce qui reste dû."""
        return self.montant - self.commande.total

    def clean(self):
        if self.declare_par_client and not (self.reference or self.capture):
            raise ValidationError(
                "Donnez la référence de la transaction ou la capture d'écran.")

    @transaction.atomic
    def valider(self, utilisateur=None):
        """Confirme l'encaissement et fait avancer la commande."""
        if self.statut == self.Statut.CONFIRME:
            raise ValidationError("Ce paiement est déjà confirmé.")
        if self.commande.statut == Commande.Statut.ANNULEE:
            raise ValidationError("Cette commande est annulée.")
        self.statut = self.Statut.CONFIRME
        self.verifie_par = utilisateur
        self.date_verification = timezone.now()
        self.motif = ""
        self.save(update_fields=["statut", "verifie_par", "date_verification", "motif"])
        commande = self.commande
        if (commande.montant_paye >= commande.total
                and commande.statut == Commande.Statut.ATTENTE_PAIEMENT):
            commande.statut = Commande.Statut.PAYEE
            commande.save(update_fields=["statut", "modifie_le"])
        return self

    @transaction.atomic
    def refuser(self, motif, utilisateur=None, annuler_commande=True):
        """Rejette la déclaration. La commande est annulée, ou laissée au
        client pour qu'il corrige."""
        if not (motif or "").strip():
            raise ValidationError("Indiquez le motif : le client le recevra.")
        if self.statut == self.Statut.CONFIRME:
            raise ValidationError(
                "Ce paiement est confirmé ; passez par une annulation de commande.")
        self.statut = self.Statut.ECHOUE if annuler_commande else self.Statut.A_CORRIGER
        self.verifie_par = utilisateur
        self.date_verification = timezone.now()
        self.motif = motif.strip()
        self.save(update_fields=["statut", "verifie_par", "date_verification", "motif"])
        if annuler_commande and self.commande.statut == Commande.Statut.ATTENTE_PAIEMENT:
            self.commande.marquer(Commande.Statut.ANNULEE, utilisateur=utilisateur)
        return self


class NumeroPaiement(ModeleHorodate):
    """Compte mobile money ou bancaire du FOFIFA, affiché au client.

    En table plutôt qu'en dur : un numéro change, et l'administrateur doit
    pouvoir le corriger sans attendre une mise en production.
    """

    mode = models.CharField("opérateur", max_length=15,
                            choices=Paiement.Mode.choices)
    numero = models.CharField("numéro", max_length=40)
    titulaire = models.CharField("titulaire du compte", max_length=150)
    actif = models.BooleanField("proposé au client", default=True)
    ordre = models.PositiveSmallIntegerField("ordre d'affichage", default=0)

    class Meta:
        verbose_name = "numéro de paiement"
        verbose_name_plural = "numéros de paiement"
        ordering = ["ordre", "mode"]
        constraints = [models.UniqueConstraint(fields=["mode", "numero"],
                                               name="numero_unique_par_mode")]

    def __str__(self):
        return f"{self.get_mode_display()} · {self.numero}"

    def clean(self):
        if self.mode == Paiement.Mode.AU_RETRAIT:
            raise ValidationError({"mode": (
                "Le paiement au retrait ne se fait sur aucun numéro.")})
