from decimal import Decimal

from django.urls import reverse

from core.outils_tests import BaseTest
from stock.models import Mouvement, Produit
from stock.services import StockInsuffisant, enregistrer_mouvement


class Mouvements(BaseTest):
    def test_entree_et_sortie_mettent_le_stock_a_jour(self):
        p = self.produit(stock=10)
        enregistrer_mouvement(p.pk, Mouvement.SORTIE, 4)
        enregistrer_mouvement(p.pk, Mouvement.ENTREE, Decimal("2.5"))
        p.refresh_from_db()
        self.assertEqual(p.quantite, Decimal("8.5"))
        self.assertEqual(p.mouvements.count(), 3)

    def test_sortie_superieure_au_stock_refusee(self):
        p = self.produit(stock=3)
        with self.assertRaises(StockInsuffisant):
            enregistrer_mouvement(p.pk, Mouvement.SORTIE, 4)
        p.refresh_from_db()
        self.assertEqual(p.quantite, 3)
        self.assertEqual(p.mouvements.count(), 1)

    def test_quantite_nulle_ou_negative_refusee(self):
        p = self.produit()
        for q in (0, -1):
            with self.assertRaises(ValueError):
                enregistrer_mouvement(p.pk, Mouvement.ENTREE, q)

    def test_inventaire_garde_l_ecart(self):
        p = self.produit(stock=10)
        m = enregistrer_mouvement(p.pk, Mouvement.INVENTAIRE, 7, motif="Comptage")
        self.assertEqual((m.quantite_avant, m.quantite_apres, m.ecart), (10, 7, -3))
        p.refresh_from_db()
        self.assertEqual(p.quantite, 7)

    def test_alerte_de_stock_bas(self):
        p = self.produit(stock=3, seuil=3)
        self.assertTrue(p.en_alerte)
        enregistrer_mouvement(p.pk, Mouvement.ENTREE, 1)
        p.refresh_from_db()
        self.assertFalse(p.en_alerte)


class Pages(BaseTest):
    def test_creer_un_produit_avec_stock_de_depart(self):
        self.connecter(self.gestionnaire)
        rep = self.client.post(reverse("produit_nouveau"), {
            "reference": "", "nom": "Huile 5 L", "unite": "litre", "prix_vente": "6500", "prix_achat": "5200",
            "seuil_alerte": "4", "actif": "on", "quantite_initiale": "12"})
        p = Produit.objects.get(nom="Huile 5 L")
        self.assertRedirects(rep, reverse("produit_detail", args=[p.pk]))
        self.assertTrue(p.reference.startswith("PRD-"))
        self.assertEqual(p.quantite, 12)
        self.assertEqual(p.mouvements.get().motif, "Stock de départ")

    def test_la_quantite_ne_se_modifie_pas_par_la_fiche(self):
        p = self.produit(stock=10)
        self.connecter(self.gestionnaire)
        self.client.post(reverse("produit_modifier", args=[p.pk]), {
            "reference": p.reference, "nom": p.nom, "unite": "piece", "prix_vente": "1", "prix_achat": "1",
            "seuil_alerte": "1", "actif": "on", "quantite": "999", "quantite_initiale": "999"})
        p.refresh_from_db()
        self.assertEqual(p.quantite, 10)

    def test_reference_en_double_refusee(self):
        p = self.produit()
        self.connecter(self.gestionnaire)
        rep = self.client.post(reverse("produit_nouveau"), {
            "reference": p.reference.lower(), "nom": "Autre", "unite": "piece", "prix_vente": "1",
            "prix_achat": "0", "seuil_alerte": "1"})
        self.assertContains(rep, "déjà utilisée")

    def test_sortie_trop_grande_affiche_une_erreur(self):
        p = self.produit(stock=2)
        self.connecter(self.gestionnaire)
        rep = self.client.post(reverse("mouvement_nouveau"), {"produit": p.pk, "type": "sortie", "quantite": "5"})
        self.assertContains(rep, "Stock insuffisant")

    def test_filtre_stock_bas(self):
        self.produit("Sucre", stock=1, seuil=5)
        self.produit("Farine", stock=50, seuil=5)
        self.connecter(self.lecteur)
        rep = self.client.get(reverse("produits") + "?alerte=1")
        self.assertContains(rep, "Sucre")
        self.assertNotContains(rep, "Farine")
