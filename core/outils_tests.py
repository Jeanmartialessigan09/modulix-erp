"""Outils communs aux tests : utilisateurs par rôle et données de base."""
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase

from core.forms import definir_role
from core.roles import ADMIN, GESTIONNAIRE, LECTURE
from stock.models import Mouvement, Produit
from stock.services import enregistrer_mouvement
from ventes.models import Client

User = get_user_model()
MDP = "Essai-Modulix-2026!"


class BaseTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = cls.utilisateur("admin", ADMIN)
        cls.gestionnaire = cls.utilisateur("gestion", GESTIONNAIRE)
        cls.lecteur = cls.utilisateur("lecteur", LECTURE)

    @staticmethod
    def utilisateur(nom, role):
        u = User.objects.create_user(nom, password=MDP)
        definir_role(u, role)
        return u

    def connecter(self, user):
        self.client.force_login(user)

    @staticmethod
    def produit(nom="Riz 25 kg", stock=10, prix="15000", seuil=3, achat="12000"):
        p = Produit.objects.create(reference=f"T-{Produit.objects.count() + 1}", nom=nom, prix_vente=Decimal(prix),
                                   prix_achat=Decimal(achat), seuil_alerte=seuil)
        if stock:
            enregistrer_mouvement(p.pk, Mouvement.ENTREE, stock, motif="Départ")
        p.refresh_from_db()
        return p

    @staticmethod
    def client_vente(nom="Boutique Awa"):
        return Client.objects.create(nom=nom, telephone="0700000000")
