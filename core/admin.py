from django.contrib import admin

from compta.models import Ecriture
from stock.models import Mouvement, Produit
from ventes.models import Client, Devis, Facture, LigneDevis, LigneFacture

from .models import Compteur, Module

admin.site.site_header = "Modulix ERP · administration technique"


@admin.register(Module)
class ModuleAdmin(admin.ModelAdmin):
    list_display = ["nom", "code", "actif", "ordre"]
    list_editable = ["actif"]


admin.site.register(Compteur)


@admin.register(Produit)
class ProduitAdmin(admin.ModelAdmin):
    list_display = ["reference", "nom", "quantite", "seuil_alerte", "prix_vente", "actif"]
    search_fields = ["reference", "nom"]
    readonly_fields = ["quantite"]


@admin.register(Mouvement)
class MouvementAdmin(admin.ModelAdmin):
    list_display = ["date", "produit", "type", "quantite", "quantite_avant", "quantite_apres", "reference"]
    list_filter = ["type"]

    def has_change_permission(self, request, obj=None):
        return False  # l'historique du stock ne se modifie pas

    def has_add_permission(self, request):
        return False


admin.site.register(Client)


class LigneDevisInline(admin.TabularInline):
    model = LigneDevis
    extra = 0


class LigneFactureInline(admin.TabularInline):
    model = LigneFacture
    extra = 0


@admin.register(Devis)
class DevisAdmin(admin.ModelAdmin):
    list_display = ["numero", "client", "date", "statut"]
    inlines = [LigneDevisInline]


@admin.register(Facture)
class FactureAdmin(admin.ModelAdmin):
    list_display = ["numero", "client", "date", "statut", "payee_le"]
    inlines = [LigneFactureInline]


@admin.register(Ecriture)
class EcritureAdmin(admin.ModelAdmin):
    list_display = ["date", "libelle", "type", "categorie", "montant", "reference", "automatique"]
    list_filter = ["type", "categorie"]
