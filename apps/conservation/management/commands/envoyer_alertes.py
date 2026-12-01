"""Alertes hebdomadaires aux curateurs.

À planifier une fois par semaine, le lundi matin :
    python manage.py envoyer_alertes

Pour voir ce qui partirait sans rien envoyer :
    python manage.py envoyer_alertes --simulation
"""
from django.core.management.base import BaseCommand

from apps.conservation.alertes import envoyer_alertes


class Command(BaseCommand):
    help = "Envoie à chaque curateur les lots à tester, bloqués et les régénérations en retard."

    def add_arguments(self, parser):
        parser.add_argument("--simulation", action="store_true",
                            help="Affiche sans envoyer.")
        parser.add_argument("--sms", action="store_true",
                            help="Ajoute un SMS de résumé au courriel.")

    def handle(self, *args, **options):
        rapport = envoyer_alertes(sms=options["sms"], simulation=options["simulation"])
        for utilisateur, total, envoye in rapport:
            if not total:
                self.stdout.write(f"{utilisateur} : rien à signaler")
            elif options["simulation"]:
                self.stdout.write(self.style.WARNING(f"{utilisateur} : {total} point(s) — simulation"))
            elif envoye:
                self.stdout.write(self.style.SUCCESS(f"{utilisateur} : {total} point(s) envoyé(s)"))
            else:
                self.stdout.write(self.style.ERROR(
                    f"{utilisateur} : {total} point(s) — envoi impossible "
                    "(adresse manquante ou serveur de courriel injoignable)"))
