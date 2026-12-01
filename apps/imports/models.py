"""Reprise des fichiers Excel tenus aujourd'hui par les départements."""
from django.conf import settings
from django.db import models


class ImportFichier(models.Model):
    """Trace chaque fichier repris : source, auteur, lignes acceptées et rejetées."""

    class TypeImport(models.TextChoices):
        ACCESSIONS = "ACCESSIONS", "Accessions"
        STOCKS = "STOCKS", "Stocks"
        PRODUITS = "PRODUITS", "Produits à vendre"

    class Statut(models.TextChoices):
        EN_ATTENTE = "EN_ATTENTE", "En attente"
        SIMULATION = "SIMULATION", "Simulation (rien enregistré)"
        TERMINE = "TERMINE", "Terminé"
        ECHEC = "ECHEC", "Échec"

    fichier = models.FileField("fichier", upload_to="imports/%Y/%m/")
    nom_original = models.CharField("nom du fichier", max_length=255, blank=True)
    type_import = models.CharField("type d'import", max_length=15,
                                   choices=TypeImport.choices,
                                   default=TypeImport.ACCESSIONS)
    departement = models.CharField("département", max_length=200, blank=True)
    utilisateur = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True,
                                    on_delete=models.SET_NULL, verbose_name="importé par")
    date = models.DateTimeField("date", auto_now_add=True)
    statut = models.CharField("statut", max_length=15, choices=Statut.choices,
                              default=Statut.EN_ATTENTE)
    lignes_total = models.PositiveIntegerField("lignes lues", default=0)
    lignes_acceptees = models.PositiveIntegerField("lignes acceptées", default=0)
    lignes_rejetees = models.PositiveIntegerField("lignes rejetées", default=0)
    rapport = models.JSONField("rapport", default=dict, blank=True)

    class Meta:
        verbose_name = "import de fichier"
        verbose_name_plural = "imports de fichiers"
        ordering = ["-date"]

    def __str__(self):
        return f"{self.nom_original or self.fichier.name} · {self.date:%d/%m/%Y}"


class LigneRejetee(models.Model):
    """Ligne qu'il faut corriger dans le fichier source avant de la réimporter."""
    import_fichier = models.ForeignKey(ImportFichier, on_delete=models.CASCADE,
                                       related_name="rejets", verbose_name="import")
    numero_ligne = models.PositiveIntegerField("n° de ligne")
    donnees = models.JSONField("données lues", default=dict)
    erreurs = models.JSONField("erreurs", default=list)

    class Meta:
        verbose_name = "ligne rejetée"
        verbose_name_plural = "lignes rejetées"
        ordering = ["import_fichier", "numero_ligne"]

    def __str__(self):
        return f"Ligne {self.numero_ligne} — {len(self.erreurs)} erreur(s)"
