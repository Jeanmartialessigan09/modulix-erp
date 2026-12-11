from datetime import timedelta
from decimal import Decimal

from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.db.models import F, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from compta.models import Ecriture
from stock.models import Mouvement, Produit
from ventes.models import Facture

from .acces import admin_requis
from .forms import NouvelUtilisateurForm, RoleForm, definir_role
from .models import Module
from .roles import ADMIN, est_admin, role

User = get_user_model()


@login_required
def tableau_de_bord(request):
    actifs = Module.codes_actifs()
    aujourd_hui = timezone.localdate()
    debut_mois = aujourd_hui.replace(day=1)
    ctx = {"aujourd_hui": aujourd_hui}
    if Module.STOCK in actifs:
        produits = Produit.objects.filter(actif=True)
        ctx["valeur_stock"] = produits.aggregate(v=Sum(F("quantite") * F("prix_achat")))["v"] or Decimal(0)
        ctx["alertes"] = produits.filter(quantite__lte=F("seuil_alerte")).order_by("quantite")[:6]
        ctx["nb_alertes"] = produits.filter(quantite__lte=F("seuil_alerte")).count()
        ctx["nb_produits"] = produits.count()
        ctx["derniers_mouvements"] = Mouvement.objects.select_related("produit")[:6]
    if Module.VENTES in actifs:
        factures = Facture.objects.prefetch_related("lignes")
        payees_mois = factures.filter(statut=Facture.PAYEE, payee_le__gte=debut_mois)
        impayees = list(factures.filter(statut=Facture.A_PAYER).select_related("client"))
        ctx["ca_mois"] = sum((f.total_ttc for f in payees_mois), Decimal(0))
        ctx["impayees_total"] = sum((f.total_ttc for f in impayees), Decimal(0))
        ctx["nb_impayees"] = len(impayees)
        ctx["en_retard"] = [f for f in impayees if f.en_retard][:6]
    if Module.COMPTA in actifs:
        ctx["tresorerie"] = Ecriture.totaux(Ecriture.objects.all())
        ctx["mois"] = Ecriture.totaux(Ecriture.objects.filter(date__gte=debut_mois))
        # recettes et dépenses des 6 derniers mois, pour le petit graphique
        barres, debut = [], debut_mois
        for _ in range(6):
            fin = (debut + timedelta(days=32)).replace(day=1)
            t = Ecriture.totaux(Ecriture.objects.filter(date__gte=debut, date__lt=fin))
            barres.append({"mois": debut, **t})
            debut = (debut - timedelta(days=1)).replace(day=1)
        barres.reverse()
        plus_haut = max([max(b["recettes"], b["depenses"]) for b in barres] + [Decimal(1)])
        for b in barres:
            b["h_recettes"] = int(b["recettes"] * 100 / plus_haut)
            b["h_depenses"] = int(b["depenses"] * 100 / plus_haut)
        ctx["barres"] = barres
    return render(request, "core/tableau_de_bord.html", ctx)


@admin_requis
def modules(request):
    if request.method == "POST":
        module = get_object_or_404(Module, pk=request.POST.get("module"))
        module.actif = not module.actif
        module.save(update_fields=["actif"])
        etat = "activé" if module.actif else "désactivé"
        messages.success(request, f"Module « {module.nom} » {etat}. Les données sont conservées.")
        return redirect("modules")
    return render(request, "core/modules.html", {"liste": Module.objects.all()})


@admin_requis
def utilisateurs(request):
    liste = [(u, role(u)) for u in User.objects.order_by("username").prefetch_related("groups")]
    return render(request, "core/utilisateurs.html", {"liste": liste})


@admin_requis
def utilisateur_nouveau(request):
    form = NouvelUtilisateurForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        messages.success(request, f"Compte « {user.username} » créé ({form.cleaned_data['role']}).")
        return redirect("utilisateurs")
    return render(request, "core/formulaire.html", {"form": form, "titre": "Nouvel utilisateur",
                                                    "retour": "utilisateurs"})


def _autres_admins_actifs(user):
    return [u for u in User.objects.filter(is_active=True).exclude(pk=user.pk) if est_admin(u)]


@admin_requis
def utilisateur_modifier(request, pk):
    cible = get_object_or_404(User, pk=pk)
    form = RoleForm(request.POST or None, initial={"role": role(cible) or "", "actif": cible.is_active})
    if request.method == "POST" and form.is_valid():
        nouveau_role, actif = form.cleaned_data["role"], form.cleaned_data["actif"]
        perd_admin = est_admin(cible) and (nouveau_role != ADMIN or not actif)
        if cible.is_superuser and nouveau_role != ADMIN:
            form.add_error("role", "Ce compte est le super-administrateur : son rôle ne peut pas être changé ici.")
        elif perd_admin and not _autres_admins_actifs(cible):
            form.add_error(None, "Il faut garder au moins un administrateur actif.")
        else:
            definir_role(cible, nouveau_role)
            cible.is_active = actif
            cible.save(update_fields=["is_active"])
            messages.success(request, f"Compte « {cible.username} » mis à jour.")
            return redirect("utilisateurs")
    return render(request, "core/formulaire.html", {"form": form, "titre": f"Rôle de {cible.username}",
                                                    "retour": "utilisateurs"})
