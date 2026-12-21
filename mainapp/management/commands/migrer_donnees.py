# mainapp/management/commands/migrer_donnees.py
import time

from django.core.management.base import BaseCommand, CommandError
from mainapp import migration_scripts as m
from mainapp.models import Ville


#export ORA_PASSWORD='...'
#ORA_PASSWORD='Afri2012' python manage.py migrer_donnees
#python manage.py migrer_donnees --liste
#python manage.py migrer_donnees                       # tout, dans l'ordre
#python manage.py migrer_donnees --etapes clients portefeuilles   # une partie seulement


def preparer_villes():
    # Etablissement.ville a default=1 : cette ville doit exister avant
    Ville.objects.get_or_create(pk=1, defaults={"nom_ville": "Libreville"})


# L'ordre compte : respecte les dépendances entre tables
ETAPES = [
    ("villes",             preparer_villes),
    ("devises",            m.recharger_devises),
    ("etablissements",     m.recharger_etablissements),
    ("qualites",           m.recharger_qualites),
    ("categories_clients", m.recharger_cat_clients),
    ("types_operations",   m.charger_types_operations),
    ("categories_actions", m.charger_cat_actions),
    ("types_titres",       m.charger_type_actions),
    ("titres",             m.charger_titres),
    ("clients",            m.charger_clients),
    ("portefeuilles",      m.charger_comptes),
    ("index",              m.charger_index),
    ("operations",         m.recharger_operations),
]


class Command(BaseCommand):
    help = "Migre les données de l'ancienne base Oracle vers la base Django"

    def add_arguments(self, parser):
        parser.add_argument("--etapes", nargs="+", help="Étapes à exécuter (par défaut : toutes)")
        parser.add_argument("--liste", action="store_true", help="Affiche les étapes disponibles")

    def handle(self, *args, **opts):
        noms = [n for n, _ in ETAPES]
        if opts["liste"]:
            self.stdout.write("\n".join(noms))
            return

        choisies = opts["etapes"] or noms
        inconnues = set(choisies) - set(noms)
        if inconnues:
            raise CommandError(f"Étapes inconnues : {', '.join(inconnues)}")

        try:
            for nom, fonction in ETAPES:
                if nom not in choisies:
                    continue
                self.stdout.write(self.style.MIGRATE_HEADING(f"==> {nom}"))
                debut = time.time()
                try:
                    fonction()
                except Exception as e:
                    raise CommandError(f"Échec à l'étape '{nom}' : {e}")
                self.stdout.write(self.style.SUCCESS(f"    OK ({time.time() - debut:.1f}s)"))
        finally:
            if m._connection:
                m._connection.close()