import base64
import re

from django.contrib.staticfiles import finders
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.db.models import Max
from django.utils.dateparse import parse_date

from mainapp.documents.pdf_mouvements import FILTRES
from mainapp.models import IndexTitre, Portefeuille, Operation, SequenceCertificat, SequenceOrdre

from django.db import transaction


def is_ajax(request):
    return request.META.get('HTTP_X_REQUESTED_WITH') == 'XMLHttpRequest'

def get_error_message_from_form(form):
    errors = []
    for field, field_errors in form.errors.items():
        errors.extend(field_errors)
    return errors[0]

def save_with_audit(form, user):
    obj = form.save(commit=False)

    if obj.pk is None:
        obj.user_id = user.id

    obj.updated_by = user.id
    obj.save()

    return obj

def repartir_plages(vendeur, acheteur, titre, nb_titres):

    with transaction.atomic():

        plages = (
            IndexTitre.objects
            .filter(portefeuille__client=vendeur,
                    portefeuille__titre=titre)
            .order_by("debut")
        )

        portef_acheteur = Portefeuille.objects.get(
            client=acheteur,
            titre=titre
        )

        restant = nb_titres

        for plage in plages:

            if restant == 0:
                break

            taille = plage.fin - plage.debut + 1

            if taille <= restant:

                IndexTitre.objects.create(
                    portefeuille=portef_acheteur,
                    debut=plage.debut,
                    fin=plage.fin
                )

                restant -= taille

                plage.delete()

            else:

                nouveau_debut = plage.fin - restant + 1

                IndexTitre.objects.create(
                    portefeuille=portef_acheteur,
                    debut=nouveau_debut,
                    fin=plage.fin
                )

                plage.fin = nouveau_debut - 1
                plage.save()

                restant = 0

        if restant > 0:
            raise Exception("Le vendeur ne possède pas assez de titres.")

def derniere_annee_op():
    derniere_date = (
        Operation.objects
        .exclude(date_ordre__isnull=True)
        .aggregate(Max('date_ordre'))['date_ordre__max']
    )
    return derniere_date.year if derniere_date else timezone.now().year

def generer_numero_certificat():
    numero = SequenceCertificat.prochain_numero()
    return f"{numero:06d}"

def generer_numero_ordre():
    numero = SequenceOrdre.prochain_numero()
    return f"{numero:06d}"

def logo_en_base64():
    chemin = "mainapp/logos/logo_AFG_Bank.png"
    fichier = finders.find(chemin)
    if not fichier:
        raise FileNotFoundError(f"Logo introuvable : {chemin}")

    with open(fichier, "rb") as f:
        contenu = base64.b64encode(f.read()).decode("ascii")
    return f"data:image/png;base64,{contenu}"

def slugify_filename(value):
    value = str(value).strip()
    value = re.sub(r'[\\/*?:"<>|]', '_', value)
    return value

def lire_criteres(request):
    try:
        debut = parse_date(request.GET.get("date_debut", ""))
        fin = parse_date(request.GET.get("date_fin", ""))
    except ValueError:
        debut = fin = None
    if not debut or not fin or debut > fin:
        raise ValueError("Veuillez choisir une période valide.")

    filtre = request.GET.get("filtre")
    choix = request.GET.get("choix", "")
    if filtre not in FILTRES or not choix.isdecimal():
        raise ValueError("Veuillez choisir une banque ou un titre.")
    modele, champ, intitule = FILTRES[filtre]
    objet = get_object_or_404(modele, pk=choix)

    operations = Operation.objects.filter(
        date_ordre__range=(debut, fin),
        **{champ: objet},
    ).order_by("date_ordre", "pk")
    return operations, debut, fin, f"{intitule} :  {objet}"