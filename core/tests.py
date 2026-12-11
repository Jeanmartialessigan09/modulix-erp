from django.urls import reverse

from core.models import Compteur, Module
from core.outils_tests import BaseTest
from core.roles import ADMIN, GESTIONNAIRE, LECTURE, role


class Acces(BaseTest):
    def test_connexion_obligatoire(self):
        for nom in ["tableau_de_bord", "produits", "clients", "journal", "modules"]:
            with self.subTest(page=nom):
                rep = self.client.get(reverse(nom))
                self.assertEqual(rep.status_code, 302)
                self.assertTrue(rep.url.startswith(reverse("connexion")))

    def test_tableau_de_bord_pour_chaque_role(self):
        for u in (self.admin, self.gestionnaire, self.lecteur):
            self.connecter(u)
            self.assertContains(self.client.get(reverse("tableau_de_bord")), "Tableau de bord")

    def test_lecture_seule_ne_modifie_rien(self):
        self.connecter(self.lecteur)
        self.assertEqual(self.client.get(reverse("produit_nouveau")).status_code, 403)
        self.assertEqual(self.client.post(reverse("client_nouveau"), {"nom": "X"}).status_code, 403)
        self.assertEqual(self.client.get(reverse("ecriture_nouvelle")).status_code, 403)
        self.assertEqual(self.client.get(reverse("produits")).status_code, 200)

    def test_seul_l_admin_gere_modules_et_utilisateurs(self):
        self.connecter(self.gestionnaire)
        self.assertEqual(self.client.get(reverse("modules")).status_code, 403)
        self.assertEqual(self.client.get(reverse("utilisateurs")).status_code, 403)
        self.connecter(self.admin)
        self.assertEqual(self.client.get(reverse("modules")).status_code, 200)
        self.assertEqual(self.client.get(reverse("utilisateurs")).status_code, 200)


class Modules(BaseTest):
    def test_module_desactive_cache_ses_pages_et_son_menu(self):
        self.connecter(self.admin)
        stock = Module.objects.get(code=Module.STOCK)
        self.client.post(reverse("modules"), {"module": stock.pk})
        self.assertFalse(Module.est_actif(Module.STOCK))
        self.assertEqual(self.client.get(reverse("produits")).status_code, 404)
        self.assertNotContains(self.client.get(reverse("tableau_de_bord")), reverse("produits"))
        self.client.post(reverse("modules"), {"module": stock.pk})
        self.assertEqual(self.client.get(reverse("produits")).status_code, 200)


class Utilisateurs(BaseTest):
    def test_creer_un_utilisateur_avec_un_role(self):
        self.connecter(self.admin)
        rep = self.client.post(reverse("utilisateur_nouveau"), {
            "username": "awa", "password1": "Un-Bon-Mot-2026", "password2": "Un-Bon-Mot-2026", "role": GESTIONNAIRE})
        self.assertEqual(rep.status_code, 302)
        from django.contrib.auth import get_user_model
        self.assertEqual(role(get_user_model().objects.get(username="awa")), GESTIONNAIRE)

    def test_on_garde_toujours_un_administrateur(self):
        self.connecter(self.admin)
        rep = self.client.post(reverse("utilisateur_modifier", args=[self.admin.pk]), {"role": LECTURE, "actif": "on"})
        self.assertContains(rep, "au moins un administrateur")
        self.assertEqual(role(self.admin), ADMIN)

    def test_un_admin_peut_en_retrograder_un_autre(self):
        autre = self.utilisateur("admin2", ADMIN)
        self.connecter(self.admin)
        self.client.post(reverse("utilisateur_modifier", args=[autre.pk]), {"role": LECTURE, "actif": "on"})
        self.assertEqual(role(autre), LECTURE)

    def test_compte_desactive_ne_peut_plus_entrer(self):
        self.connecter(self.admin)
        self.client.post(reverse("utilisateur_modifier", args=[self.gestionnaire.pk]), {"role": GESTIONNAIRE})
        self.client.logout()
        from core.outils_tests import MDP
        self.assertFalse(self.client.login(username="gestion", password=MDP))


class Numerotation(BaseTest):
    def test_compteur_sans_doublon(self):
        valeurs = [Compteur.suivant("essai") for _ in range(5)]
        self.assertEqual(valeurs, [1, 2, 3, 4, 5])
        self.assertEqual(Compteur.suivant("autre"), 1)


class Demonstration(BaseTest):
    def test_donnees_demo_coherentes(self):
        from django.core.management import call_command
        from io import StringIO
        from compta.models import Ecriture
        from stock.models import Produit
        from ventes.models import Facture
        sortie = StringIO()
        call_command("donnees_demo", stdout=sortie)
        self.assertIn("Mot de passe commun", sortie.getvalue())
        self.assertEqual(Produit.objects.filter(quantite__lt=0).count(), 0)
        self.assertEqual(Produit.objects.get(reference="PRD-0010").quantite, 2)  # sable fin, sous le seuil
        payees = Facture.objects.filter(statut=Facture.PAYEE)
        self.assertEqual(Ecriture.objects.filter(automatique=True).count(), payees.count())
        self.assertGreater(Ecriture.totaux(Ecriture.objects.all())["solde"], 0)
        from django.core.management.base import CommandError
        with self.assertRaises(CommandError):  # jamais sur une base qui contient déjà des données
            call_command("donnees_demo", stdout=StringIO())
