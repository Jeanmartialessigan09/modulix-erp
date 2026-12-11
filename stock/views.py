from django.contrib import messages
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import F, Q
from django.shortcuts import get_object_or_404, redirect, render

from core.acces import module_requis
from core.models import Module

from .forms import InventaireForm, MouvementForm, ProduitForm
from .models import Mouvement, Produit
from .services import StockInsuffisant, enregistrer_mouvement, nouvelle_reference

STOCK = Module.STOCK


@module_requis(STOCK)
def produits(request):
    qs = Produit.objects.all()
    q = request.GET.get("q", "").strip()
    if q:
        qs = qs.filter(Q(nom__icontains=q) | Q(reference__icontains=q))
    if request.GET.get("alerte"):
        qs = qs.filter(actif=True, quantite__lte=F("seuil_alerte"))
    page = Paginator(qs, 25).get_page(request.GET.get("page"))
    return render(request, "stock/produits.html", {"page": page, "q": q, "alerte": bool(request.GET.get("alerte"))})


@module_requis(STOCK)
def produit_detail(request, pk):
    produit = get_object_or_404(Produit, pk=pk)
    return render(request, "stock/produit_detail.html",
                  {"produit": produit, "mouvements": produit.mouvements.select_related("auteur")[:50]})


@module_requis(STOCK, ecriture=True)
def produit_form(request, pk=None):
    produit = get_object_or_404(Produit, pk=pk) if pk else None
    form = ProduitForm(request.POST or None, instance=produit)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            obj = form.save(commit=False)
            if not obj.reference:
                obj.reference = nouvelle_reference()
            obj.save()
            depart = form.cleaned_data.get("quantite_initiale")
            if produit is None and depart:
                enregistrer_mouvement(obj.pk, Mouvement.ENTREE, depart, auteur=request.user, motif="Stock de départ")
        messages.success(request, f"Produit « {obj.nom} » enregistré.")
        return redirect("produit_detail", pk=obj.pk)
    titre = f"Modifier {produit.nom}" if produit else "Nouveau produit"
    return render(request, "core/formulaire.html", {"form": form, "titre": titre, "retour": "produits"})


@module_requis(STOCK)
def mouvements(request):
    qs = Mouvement.objects.select_related("produit", "auteur")
    type_ = request.GET.get("type", "")
    if type_ in dict(Mouvement.TYPES):
        qs = qs.filter(type=type_)
    page = Paginator(qs, 30).get_page(request.GET.get("page"))
    return render(request, "stock/mouvements.html", {"page": page, "type": type_, "types": Mouvement.TYPES})


@module_requis(STOCK, ecriture=True)
def mouvement_nouveau(request):
    initial = {"produit": request.GET.get("produit"), "type": request.GET.get("type", Mouvement.ENTREE)}
    form = MouvementForm(request.POST or None, initial=initial)
    if request.method == "POST" and form.is_valid():
        d = form.cleaned_data
        try:
            mvt = enregistrer_mouvement(d["produit"].pk, d["type"], d["quantite"], auteur=request.user,
                                        motif=d["motif"])
        except StockInsuffisant as e:
            form.add_error("quantite", str(e))
        else:
            messages.success(request, f"{mvt.get_type_display()} enregistrée : {mvt.produit.nom} passe à "
                                      f"{mvt.quantite_apres.normalize():f} {mvt.produit.get_unite_display()}.")
            return redirect("produit_detail", pk=mvt.produit_id)
    return render(request, "core/formulaire.html", {"form": form, "titre": "Entrée ou sortie de stock",
                                                    "retour": "mouvements"})


@module_requis(STOCK, ecriture=True)
def inventaire(request, pk):
    produit = get_object_or_404(Produit, pk=pk)
    form = InventaireForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        mvt = enregistrer_mouvement(produit.pk, Mouvement.INVENTAIRE, form.cleaned_data["quantite"],
                                    auteur=request.user, motif=form.cleaned_data["motif"] or "Inventaire")
        messages.success(request, f"Inventaire enregistré (écart : {mvt.ecart.normalize():f}).")
        return redirect("produit_detail", pk=produit.pk)
    return render(request, "core/formulaire.html",
                  {"form": form, "titre": f"Inventaire · {produit.nom}", "retour": "produits",
                   "aide": f"Stock enregistré : {produit.quantite.normalize():f} {produit.get_unite_display()}. "
                           "Saisissez la quantité réellement comptée : l'écart est gardé dans l'historique."})
