from django.contrib import messages
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from core.acces import module_requis
from core.models import Module
from stock.models import Produit
from stock.services import StockInsuffisant

from .forms import ClientForm, DevisForm, LignesDevis
from .models import Client, Devis, Facture
from .services import OperationRefusee, annuler_facture, facturer_devis, marquer_payee, numero

VENTES = Module.VENTES


# ------------------------------------------------------------------ clients
@module_requis(VENTES)
def clients(request):
    qs = Client.objects.all()
    q = request.GET.get("q", "").strip()
    if q:
        qs = qs.filter(Q(nom__icontains=q) | Q(telephone__icontains=q) | Q(email__icontains=q))
    return render(request, "ventes/clients.html", {"page": Paginator(qs, 25).get_page(request.GET.get("page")),
                                                   "q": q})


@module_requis(VENTES)
def client_detail(request, pk):
    client = get_object_or_404(Client, pk=pk)
    return render(request, "ventes/client_detail.html", {
        "client": client,
        "devis": Devis.objects.filter(client=client).prefetch_related("lignes")[:20],
        "factures": Facture.objects.filter(client=client).prefetch_related("lignes")[:20]})


@module_requis(VENTES, ecriture=True)
def client_form(request, pk=None):
    client = get_object_or_404(Client, pk=pk) if pk else None
    form = ClientForm(request.POST or None, instance=client)
    if request.method == "POST" and form.is_valid():
        obj = form.save()
        messages.success(request, f"Client « {obj.nom} » enregistré.")
        return redirect("client_detail", pk=obj.pk)
    return render(request, "core/formulaire.html", {"form": form, "titre": "Modifier le client" if client else
                                                    "Nouveau client", "retour": "clients"})


# ------------------------------------------------------------------ devis
@module_requis(VENTES)
def devis_liste(request):
    qs = Devis.objects.select_related("client").prefetch_related("lignes")
    statut = request.GET.get("statut", "")
    if statut in dict(Devis.STATUTS):
        qs = qs.filter(statut=statut)
    return render(request, "ventes/devis_liste.html", {"page": Paginator(qs, 25).get_page(request.GET.get("page")),
                                                       "statut": statut, "statuts": Devis.STATUTS})


@module_requis(VENTES)
def devis_detail(request, pk):
    devis = get_object_or_404(Devis.objects.select_related("client"), pk=pk)
    return render(request, "ventes/document.html", {"doc": devis, "est_devis": True})


@module_requis(VENTES, ecriture=True)
def devis_form(request, pk=None):
    devis = get_object_or_404(Devis, pk=pk) if pk else None
    if devis and not devis.modifiable:
        messages.error(request, "Ce devis ne peut plus être modifié.")
        return redirect("devis_detail", pk=devis.pk)
    form = DevisForm(request.POST or None, instance=devis)
    if "client" in request.GET and not devis:
        form.initial["client"] = request.GET["client"]
    lignes = LignesDevis(request.POST or None, instance=devis or Devis())
    if request.method == "POST" and form.is_valid() and lignes.is_valid():
        with transaction.atomic():
            obj = form.save(commit=False)
            if not obj.pk:
                obj.numero = numero("DEV", obj.date)
                obj.auteur = request.user
            obj.save()
            lignes.instance = obj
            lignes.save()
        messages.success(request, f"Devis {obj.numero} enregistré.")
        return redirect("devis_detail", pk=obj.pk)
    produits_prix = {p.pk: {"nom": p.nom, "prix": str(p.prix_vente)} for p in Produit.objects.filter(actif=True)}
    return render(request, "ventes/devis_form.html", {"form": form, "lignes": lignes, "devis": devis,
                                                      "produits_prix": produits_prix})


TRANSITIONS = {"envoyer": (Devis.BROUILLON, Devis.ENVOYE), "accepter": (Devis.ENVOYE, Devis.ACCEPTE),
               "refuser": (Devis.ENVOYE, Devis.REFUSE)}


@require_POST
@module_requis(VENTES, ecriture=True)
def devis_statut(request, pk, action):
    if action not in TRANSITIONS:
        return redirect("devis_detail", pk=pk)
    depart, arrivee = TRANSITIONS[action]
    if Devis.objects.filter(pk=pk, statut=depart).update(statut=arrivee):
        messages.success(request, f"Devis passé à « {dict(Devis.STATUTS)[arrivee]} ».")
    else:
        messages.error(request, "Ce changement n'est pas possible dans l'état actuel du devis.")
    return redirect("devis_detail", pk=pk)


@require_POST
@module_requis(VENTES, ecriture=True)
def devis_facturer(request, pk):
    try:
        facture = facturer_devis(pk, auteur=request.user)
    except (OperationRefusee, StockInsuffisant) as e:
        messages.error(request, f"Facture non créée : {e}")
        return redirect("devis_detail", pk=pk)
    messages.success(request, f"Facture {facture.numero} créée à partir du devis.")
    return redirect("facture_detail", pk=facture.pk)


# ------------------------------------------------------------------ factures
@module_requis(VENTES)
def factures(request):
    qs = Facture.objects.select_related("client").prefetch_related("lignes")
    statut = request.GET.get("statut", "")
    if statut in dict(Facture.STATUTS):
        qs = qs.filter(statut=statut)
    return render(request, "ventes/factures.html", {"page": Paginator(qs, 25).get_page(request.GET.get("page")),
                                                    "statut": statut, "statuts": Facture.STATUTS})


@module_requis(VENTES)
def facture_detail(request, pk):
    facture = get_object_or_404(Facture.objects.select_related("client", "devis"), pk=pk)
    return render(request, "ventes/document.html", {"doc": facture, "est_devis": False})


@module_requis(VENTES)
def imprimer(request, genre, pk):
    modele = Devis if genre == "devis" else Facture
    doc = get_object_or_404(modele.objects.select_related("client"), pk=pk)
    return render(request, "ventes/imprimer.html", {"doc": doc, "est_devis": modele is Devis})


@require_POST
@module_requis(VENTES, ecriture=True)
def facture_payer(request, pk):
    try:
        facture = marquer_payee(pk, auteur=request.user)
    except OperationRefusee as e:
        messages.error(request, str(e))
    else:
        messages.success(request, f"Facture {facture.numero} marquée payée.")
    return redirect("facture_detail", pk=pk)


@require_POST
@module_requis(VENTES, ecriture=True)
def facture_annuler(request, pk):
    try:
        facture = annuler_facture(pk, auteur=request.user)
    except OperationRefusee as e:
        messages.error(request, str(e))
    else:
        messages.success(request, f"Facture {facture.numero} annulée : le stock sorti est revenu.")
    return redirect("facture_detail", pk=pk)
