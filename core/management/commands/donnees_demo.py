"""Remplit une base VIDE avec une entreprise de démonstration (quincaillerie à Abidjan).

    python manage.py migrate
    python manage.py donnees_demo

Trois comptes sont créés : demo-admin, demo-gestion et demo-lecture. Leur mot de passe
n'est jamais écrit dans le code : il est lu dans la variable MODULIX_DEMO_MDP ou, à défaut,
tiré au hasard et affiché une seule fois dans le terminal.
"""
import os
import random
import secrets
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from compta.models import Ecriture
from core.forms import definir_role
from core.roles import ADMIN, GESTIONNAIRE, LECTURE
from stock.models import Mouvement, Produit
from stock.services import enregistrer_mouvement
from ventes.models import Client, Devis, Facture, LigneDevis
from ventes.services import facturer_devis, marquer_payee, numero

PRODUITS = [  # nom, unité, prix de vente, prix d'achat, stock, seuil
    ("Ciment CPJ 45 · sac 50 kg", "piece", 5500, 4700, 180, 40),
    ("Fer à béton 10 mm · barre 12 m", "piece", 4200, 3500, 95, 30),
    ("Fer à béton 8 mm · barre 12 m", "piece", 2900, 2400, 22, 30),
    ("Peinture à eau blanche · seau 25 kg", "piece", 18500, 14000, 14, 5),
    ("Tôle ondulée galvanisée 0,35", "piece", 6500, 5200, 60, 20),
    ("Contreplaqué 15 mm", "piece", 16000, 12500, 3, 6),
    ("Fil électrique 2,5 mm² · rouleau 100 m", "piece", 32000, 26000, 9, 4),
    ("Tube PVC Ø100 · 4 m", "piece", 7500, 5800, 35, 10),
    ("Pointes 70 mm", "kg", 1500, 1100, 48, 15),
    ("Sable fin", "metre", 9000, 6500, 2, 5),
]
CLIENTS = [
    ("BTP Konan & Fils", "0707 12 34 56", "Yopougon, Abidjan"),
    ("Entreprise Bâtir Plus", "0505 98 76 54", "Cocody Angré, Abidjan"),
    ("Mme Traoré Awa", "0101 22 33 44", "Abobo, Abidjan"),
    ("Groupe scolaire Les Lauriers", "0707 45 45 45", "Bingerville"),
    ("M. Yao Kouassi", "0545 67 89 10", "Marcory, Abidjan"),
    ("Résidence Les Palmiers", "0748 11 22 33", "Grand-Bassam"),
]


class Command(BaseCommand):
    help = "Crée une entreprise de démonstration dans une base vide (comptes, produits, ventes, comptabilité)."

    def handle(self, *args, **options):
        if Produit.objects.exists() or Client.objects.exists() or Ecriture.objects.exists():
            raise CommandError("La base contient déjà des données : la démonstration ne se lance que sur une base vide.")
        mdp = os.environ.get("MODULIX_DEMO_MDP") or secrets.token_urlsafe(12)
        random.seed(2026)
        with transaction.atomic():
            admin = self.compte("demo-admin", "Aïcha", "Koné", ADMIN, mdp)
            self.compte("demo-gestion", "Serge", "N'Guessan", GESTIONNAIRE, mdp)
            self.compte("demo-lecture", "Paul", "Bamba", LECTURE, mdp)
            produits = [Produit.objects.create(reference=f"PRD-{i:04d}", nom=nom, unite=unite, prix_vente=vente,
                                               prix_achat=achat, seuil_alerte=seuil)
                        for i, (nom, unite, vente, achat, _stock, seuil) in enumerate(PRODUITS, 1)]
            clients = [Client.objects.create(nom=n, telephone=t, adresse=a) for n, t, a in CLIENTS]
            self.creer_ventes(admin, produits, clients)
            self.creer_depenses(admin)
        self.stdout.write(self.style.SUCCESS("Démonstration prête : comptes demo-admin, demo-gestion, demo-lecture."))
        if not os.environ.get("MODULIX_DEMO_MDP"):
            self.stdout.write(f"Mot de passe commun (affiché une seule fois) : {mdp}")

    @staticmethod
    def compte(username, prenom, nom, role, mdp):
        u = get_user_model().objects.create_user(username, password=mdp, first_name=prenom, last_name=nom)
        definir_role(u, role)
        return u

    def creer_ventes(self, auteur, produits, clients):
        aujourd_hui = timezone.localdate()
        il_y_a = lambda jours: timezone.now() - timedelta(days=jours)  # noqa: E731
        # 15 devis acceptés répartis sur les 6 derniers mois, pour remplir le graphique
        acceptes = [(k, self.devis(clients[k % len(clients)], aujourd_hui - timedelta(days=165 - k * 11), produits,
                                   auteur, Devis.ACCEPTE)) for k in range(15)]
        # Stock de départ calculé pour finir au niveau voulu (quelques produits sous le seuil d'alerte)
        receptions = {0: 120, 4: 40}  # livraisons fournisseur de la semaine (≤ stock final)
        for i, p in enumerate(produits):
            vendu = sum(l.quantite for _, d in acceptes for l in d.lignes.all() if l.produit_id == p.pk)
            depart = vendu + PRODUITS[i][4] - receptions.get(i, 0)
            enregistrer_mouvement(p.pk, Mouvement.ENTREE, depart, auteur=auteur, motif="Stock de départ")
            Mouvement.objects.filter(produit=p).update(date=il_y_a(180))
        for k, devis in acceptes:
            facture = facturer_devis(devis.pk, auteur=auteur)
            Facture.objects.filter(pk=facture.pk).update(date=devis.date, echeance=devis.date + timedelta(days=30))
            Mouvement.objects.filter(reference=facture.numero).update(date=il_y_a(165 - k * 11))
            if k in (6, 14):
                continue  # restent à encaisser (dont une en retard)
            paye = devis.date + timedelta(days=random.randint(3, 15)) if k < 12 else \
                aujourd_hui - timedelta(days=random.randint(1, 8))
            marquer_payee(facture.pk, auteur=auteur, jour=min(paye, aujourd_hui))
        for (i, qte), jours in zip(receptions.items(), (3, 1)):
            m = enregistrer_mouvement(produits[i].pk, Mouvement.ENTREE, qte, auteur=auteur,
                                      motif="Réception fournisseur", reference=f"BL-{4410 + i}")
            Mouvement.objects.filter(pk=m.pk).update(date=il_y_a(jours))
        # Devis en cours, dans tous les états
        for statut, client in [(Devis.BROUILLON, clients[2]), (Devis.ENVOYE, clients[3]),
                               (Devis.ENVOYE, clients[5]), (Devis.REFUSE, clients[4])]:
            self.devis(client, aujourd_hui - timedelta(days=random.randint(1, 9)), produits, auteur, statut)

    @staticmethod
    def devis(client, jour, produits, auteur, statut):
        d = Devis.objects.create(numero=numero("DEV", jour), client=client, date=jour, statut=statut, auteur=auteur,
                                 valide_jusqu_au=jour + timedelta(days=30), taux_tva=Decimal(18))
        for p in random.sample(produits[:5] + produits[7:9], 3):
            LigneDevis.objects.create(devis=d, produit=p, designation=p.nom, quantite=random.choice([20, 30, 40, 60]),
                                      prix_unitaire=p.prix_vente)
        if random.random() < 0.5:
            LigneDevis.objects.create(devis=d, designation="Livraison sur chantier", quantite=1,
                                      prix_unitaire=Decimal(15000))
        return d

    @staticmethod
    def creer_depenses(auteur):
        aujourd_hui = timezone.localdate()
        debut = aujourd_hui.replace(day=1)
        for m in range(6):
            mois = debut
            for _ in range(m):
                mois = (mois - timedelta(days=1)).replace(day=1)
            for jour, libelle, cat, montant in [(2, "Loyer du magasin", "loyer", 250000),
                                                (28, "Salaires (3 employés)", "salaire", 420000),
                                                (15, "Facture CIE électricité", "services", random.randint(35, 60) * 1000),
                                                (10, "Transport des marchandises", "transport", random.randint(40, 90) * 1000)]:
                date = mois.replace(day=jour)
                if date <= aujourd_hui:
                    Ecriture.objects.create(date=date, libelle=libelle, type=Ecriture.DEPENSE, categorie=cat,
                                            montant=montant, auteur=auteur)
            for jour in (7, 14, 21, 28):  # petites ventes au comptoir, sans facture
                date = mois.replace(day=jour)
                if date <= aujourd_hui:
                    Ecriture.objects.create(date=date, libelle="Ventes au comptoir de la semaine", type=Ecriture.RECETTE,
                                            categorie="vente", montant=random.randint(12, 30) * 10000, auteur=auteur)
