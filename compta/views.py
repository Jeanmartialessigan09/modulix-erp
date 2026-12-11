from datetime import date

from django.contrib import messages
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from core.acces import module_requis
from core.models import Module

from .forms import EcritureForm
from .models import Ecriture

COMPTA = Module.COMPTA


def _mois_demande(request):
    """?mois=2026-12 ; sinon le mois en cours."""
    try:
        annee, mois = map(int, request.GET.get("mois", "").split("-"))
        return date(annee, mois, 1)
    except (ValueError, TypeError):
        return timezone.localdate().replace(day=1)


@module_requis(COMPTA)
def journal(request):
    debut = _mois_demande(request)
    fin = date(debut.year + debut.month // 12, debut.month % 12 + 1, 1)
    precedent = date(debut.year - (debut.month == 1), (debut.month - 2) % 12 + 1, 1)
    qs = Ecriture.objects.filter(date__gte=debut, date__lt=fin).select_related("auteur")
    type_ = request.GET.get("type", "")
    if type_ in dict(Ecriture.TYPES):
        qs = qs.filter(type=type_)
    return render(request, "compta/journal.html", {
        "page": Paginator(qs, 30).get_page(request.GET.get("page")), "debut": debut, "suivant": fin,
        "precedent": precedent, "type": type_, "totaux_mois": Ecriture.totaux(qs),
        "tresorerie": Ecriture.totaux(Ecriture.objects.all())})


@module_requis(COMPTA, ecriture=True)
def ecriture_nouvelle(request):
    form = EcritureForm(request.POST or None, initial={"type": request.GET.get("type", Ecriture.DEPENSE)})
    if request.method == "POST" and form.is_valid():
        e = form.save(commit=False)
        e.auteur = request.user
        e.save()
        messages.success(request, f"{e.get_type_display()} « {e.libelle} » enregistrée.")
        return redirect(f"{reverse('journal')}?mois={e.date:%Y-%m}")
    return render(request, "core/formulaire.html", {"form": form, "titre": "Nouvelle écriture", "retour": "journal"})


@require_POST
@module_requis(COMPTA, ecriture=True)
def ecriture_supprimer(request, pk):
    e = get_object_or_404(Ecriture, pk=pk)
    if e.automatique:
        messages.error(request, "Cette écriture vient d'une facture payée : elle ne se supprime pas à la main.")
    else:
        e.delete()
        messages.success(request, "Écriture supprimée.")
    return redirect(f"{reverse('journal')}?mois={e.date:%Y-%m}")
