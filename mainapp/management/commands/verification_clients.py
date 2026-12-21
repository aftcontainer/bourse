from mainapp.models import Client
from mainapp.migration_scripts import get_connection


def verifier_clients():
    cursor1 = get_connection().cursor()
    cursor1.execute("SELECT * FROM REFCLIENT")
    Client.objects.all().delete()

    for row in cursor1:
        if not Client.objects.filter(old_id=row[0]).exists():
            print(f"Client ID: {row[0]}")






# mainapp/management/commands/verifier_clients.py
import csv

from django.core.management.base import BaseCommand, CommandError

from mainapp.migration_scripts import get_connection
from mainapp.models import Client


class Command(BaseCommand):
    help = "Liste les NUMSOUS de REFCLIENT (Oracle) absents de CLIENT.old_id (Django)"

    def add_arguments(self, parser):
        parser.add_argument("--csv", help="Enregistre la liste dans ce fichier CSV")
        parser.add_argument("--colonne", default="NUMSOUS",
                            help="Nom de la colonne identifiant dans REFCLIENT (défaut : NUMSOUS)")

    def handle(self, *args, **opts):
        connexion = get_connection()
        try:
            cur = connexion.cursor()
            cur.execute(f"SELECT {opts['colonne']} FROM REFCLIENT")
            source = [int(r[0]) for r in cur if r[0] is not None]
            cur.close()
        except Exception as e:
            raise CommandError(f"Lecture de REFCLIENT impossible : {e}")
        finally:
            connexion.close()

        dans_django = set(
            Client.objects.exclude(old_id__isnull=True)
            .values_list("old_id", flat=True)
        )

        manquants = sorted(set(source) - dans_django)

        self.stdout.write(f"REFCLIENT         : {len(source)} lignes "
                          f"({len(set(source))} identifiants distincts)")
        self.stdout.write(f"CLIENT            : {Client.objects.count()} lignes "
                          f"({len(dans_django)} old_id distincts)")
        self.stdout.write(self.style.WARNING(f"Absents de CLIENT : {len(manquants)}"))

        for numsous in manquants:
            self.stdout.write(str(numsous))

        if opts["csv"]:
            with open(opts["csv"], "w", newline="", encoding="utf-8-sig") as f:
                w = csv.writer(f, delimiter=";")
                w.writerow(["numsous"])
                w.writerows([n] for n in manquants)
            self.stdout.write(self.style.SUCCESS(f"Fichier enregistré : {opts['csv']}"))