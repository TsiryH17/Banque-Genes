"""Socle commun : utilisateurs, rôles, traçabilité."""
from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.db import models


class Domaine(models.TextChoices):
    """Domaines de recherche du FOFIFA couverts par la collection de semences."""
    VEGETAL = "VEGETAL", "Végétal — cultures"
    FORESTIER = "FORESTIER", "Forestier"
    ANIMAL = "ANIMAL", "Animal — élevage"
    AQUACOLE = "AQUACOLE", "Aquacole"


class Role(models.TextChoices):
    ADMIN = "ADMIN", "Administrateur"
    CURATEUR = "CURATEUR", "Gestionnaire de collection"
    TECHNICIEN = "TECHNICIEN", "Technicien"
    COMMERCIAL = "COMMERCIAL", "Responsable commercial"
    DIRECTION = "DIRECTION", "Direction"


class Utilisateur(AbstractUser):
    """Agent du FOFIFA. Le rôle décide des droits, le périmètre les limite."""
    role = models.CharField("rôle", max_length=20, choices=Role.choices,
                            default=Role.TECHNICIEN)
    telephone = models.CharField("téléphone", max_length=30, blank=True)
    fonction = models.CharField("fonction", max_length=150, blank=True)
    # Périmètre : un curateur ne travaille que sur ses sites et ses domaines.
    sites = models.ManyToManyField("referentiels.Site", blank=True,
                                   related_name="agents", verbose_name="sites")
    domaines = models.JSONField("domaines", default=list, blank=True,
                                help_text="Liste de codes de domaine ; vide = tous.")
    # Posé quand l'administrateur crée le compte ou réinitialise le mot de
    # passe : tant qu'il est vrai, l'application n'ouvre que l'écran de
    # changement. Un mot de passe provisoire qui reste en place des mois
    # finit affiché sur un papier collé à l'écran.
    doit_changer_mot_de_passe = models.BooleanField(
        "doit changer son mot de passe", default=False)

    # -- Demande d'accès ----------------------------------------------------
    # Un agent peut demander un accès lui-même : le compte existe alors, mais
    # n'ouvre rien tant qu'un administrateur ne l'a pas validé. Deux champs
    # distincts : `is_active` dit si l'accès fonctionne, celui-ci dit s'il
    # attend une décision. Un compte fermé et une demande en attente sont
    # tous deux inactifs, et ne se traitent pas pareil.
    demande_en_attente = models.BooleanField("demande d'accès en attente",
                                             default=False, db_index=True)
    message_demande = models.TextField(
        "message de la demande", blank=True,
        help_text="Ce que l'agent a écrit pour justifier sa demande.")
    date_demande = models.DateTimeField("date de la demande", null=True, blank=True)

    class Meta:
        verbose_name = "utilisateur"
        verbose_name_plural = "utilisateurs"
        ordering = ["last_name", "first_name", "username"]

    def __str__(self):
        nom = self.get_full_name().strip()
        return nom or self.username

    # -- Périmètre ----------------------------------------------------------
    @property
    def voit_tout(self):
        return self.role in (Role.ADMIN, Role.DIRECTION) or self.is_superuser

    def couvre_domaine(self, domaine):
        return self.voit_tout or not self.domaines or domaine in self.domaines

    def couvre_site(self, site_id):
        if self.voit_tout:
            return True
        perimetre = list(self.sites.values_list("pk", flat=True))
        return not perimetre or site_id in perimetre


class ModeleHorodate(models.Model):
    """Base abstraite : qui a créé et modifié l'enregistrement, et quand."""
    cree_le = models.DateTimeField("créé le", auto_now_add=True)
    modifie_le = models.DateTimeField("modifié le", auto_now=True)
    cree_par = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True,
                                 on_delete=models.SET_NULL, related_name="+",
                                 verbose_name="créé par")
    modifie_par = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True,
                                    on_delete=models.SET_NULL, related_name="+",
                                    verbose_name="modifié par")

    class Meta:
        abstract = True


class JournalAudit(models.Model):
    """Journal non modifiable des actions sensibles (section 11 du cahier des charges)."""

    class Action(models.TextChoices):
        CREATION = "CREATION", "Création"
        MODIFICATION = "MODIFICATION", "Modification"
        SUPPRESSION = "SUPPRESSION", "Suppression"
        SORTIE = "SORTIE", "Sortie de matériel"
        VALIDATION = "VALIDATION", "Validation"
        IMPORT = "IMPORT", "Import de fichier"
        CONNEXION = "CONNEXION", "Connexion"

    date = models.DateTimeField("date", auto_now_add=True, db_index=True)
    utilisateur = models.ForeignKey(settings.AUTH_USER_MODEL, null=True,
                                    on_delete=models.SET_NULL, verbose_name="utilisateur")
    action = models.CharField("action", max_length=20, choices=Action.choices)
    modele = models.CharField("modèle", max_length=80)
    objet_id = models.CharField("identifiant de l'objet", max_length=50, blank=True)
    libelle = models.CharField("libellé", max_length=255, blank=True)
    details = models.JSONField("détails", default=dict, blank=True)
    adresse_ip = models.GenericIPAddressField("adresse IP", null=True, blank=True)

    class Meta:
        verbose_name = "entrée du journal d'audit"
        verbose_name_plural = "journal d'audit"
        ordering = ["-date"]
        indexes = [models.Index(fields=["modele", "objet_id"])]

    def __str__(self):
        return f"{self.date:%d/%m/%Y %H:%M} · {self.get_action_display()} · {self.modele}"

    def save(self, *args, **kwargs):
        if self.pk:
            raise ValueError("Le journal d'audit ne peut pas être modifié.")
        super().save(*args, **kwargs)

    @classmethod
    def tracer(cls, utilisateur, action, instance, libelle="", **details):
        """Raccourci appelé par les vues et les services."""
        return cls.objects.create(
            utilisateur=utilisateur if getattr(utilisateur, "pk", None) else None,
            action=action,
            modele=instance.__class__.__name__,
            objet_id=str(getattr(instance, "pk", "")),
            libelle=libelle or str(instance)[:255],
            details=details,
        )
