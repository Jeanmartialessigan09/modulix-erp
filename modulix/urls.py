from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import path

from compta import views as compta
from core import views as core
from stock import views as stock
from ventes import views as ventes

urlpatterns = [
    path("", core.tableau_de_bord, name="tableau_de_bord"),
    path("connexion/", auth_views.LoginView.as_view(template_name="core/connexion.html",
                                                    redirect_authenticated_user=True), name="connexion"),
    path("deconnexion/", auth_views.LogoutView.as_view(), name="deconnexion"),
    path("modules/", core.modules, name="modules"),
    path("utilisateurs/", core.utilisateurs, name="utilisateurs"),
    path("utilisateurs/nouveau/", core.utilisateur_nouveau, name="utilisateur_nouveau"),
    path("utilisateurs/<int:pk>/", core.utilisateur_modifier, name="utilisateur_modifier"),
    # Produits et stock
    path("stock/", stock.produits, name="produits"),
    path("stock/produits/nouveau/", stock.produit_form, name="produit_nouveau"),
    path("stock/produits/<int:pk>/", stock.produit_detail, name="produit_detail"),
    path("stock/produits/<int:pk>/modifier/", stock.produit_form, name="produit_modifier"),
    path("stock/produits/<int:pk>/inventaire/", stock.inventaire, name="inventaire"),
    path("stock/mouvements/", stock.mouvements, name="mouvements"),
    path("stock/mouvements/nouveau/", stock.mouvement_nouveau, name="mouvement_nouveau"),
    # Ventes
    path("ventes/clients/", ventes.clients, name="clients"),
    path("ventes/clients/nouveau/", ventes.client_form, name="client_nouveau"),
    path("ventes/clients/<int:pk>/", ventes.client_detail, name="client_detail"),
    path("ventes/clients/<int:pk>/modifier/", ventes.client_form, name="client_modifier"),
    path("ventes/devis/", ventes.devis_liste, name="devis_liste"),
    path("ventes/devis/nouveau/", ventes.devis_form, name="devis_nouveau"),
    path("ventes/devis/<int:pk>/", ventes.devis_detail, name="devis_detail"),
    path("ventes/devis/<int:pk>/modifier/", ventes.devis_form, name="devis_modifier"),
    path("ventes/devis/<int:pk>/facturer/", ventes.devis_facturer, name="devis_facturer"),
    path("ventes/devis/<int:pk>/statut/<str:action>/", ventes.devis_statut, name="devis_statut"),
    path("ventes/factures/", ventes.factures, name="factures"),
    path("ventes/factures/<int:pk>/", ventes.facture_detail, name="facture_detail"),
    path("ventes/factures/<int:pk>/payer/", ventes.facture_payer, name="facture_payer"),
    path("ventes/factures/<int:pk>/annuler/", ventes.facture_annuler, name="facture_annuler"),
    path("ventes/devis/<int:pk>/imprimer/", ventes.imprimer, {"genre": "devis"}, name="devis_imprimer"),
    path("ventes/factures/<int:pk>/imprimer/", ventes.imprimer, {"genre": "facture"}, name="facture_imprimer"),
    # Comptabilité
    path("comptabilite/", compta.journal, name="journal"),
    path("comptabilite/nouvelle/", compta.ecriture_nouvelle, name="ecriture_nouvelle"),
    path("comptabilite/<int:pk>/supprimer/", compta.ecriture_supprimer, name="ecriture_supprimer"),
    path("admin/", admin.site.urls),
]
