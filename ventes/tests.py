from datetime import date
from decimal import Decimal

from django.urls import reverse
from django.utils import timezone

from compta.models import Ecriture
from core.models import Module
from core.outils_tests import BaseTest
from stock.models import Mouvement
from ventes.models import Devis, Facture, LigneDevis
from ventes.services import OperationRefusee, annuler_facture, facturer_devis, marquer_payee


class OutilsVentes(BaseTest):
    def devis(self, lignes, statut=Devis.ACCEPTE, tva=18):
        d = Devis.objects.create(numero=f"DEV-T-{Devis.objects.count() + 1}", client=self.client_vente(),
                                 date=timezone.localdate(), statut=statut, taux_tva=tva)
        for produit, designation, qte, prix in lignes:
            LigneDevis.objects.create(devis=d, produit=produit, designation=designation, quantite=qte,
                                      prix_unitaire=Decimal(prix))
        return d


class Totaux(OutilsVentes):
    def test_totaux_ht_tva_ttc(self):
        d = self.devis([(None, "Installation", 2, "10000"), (None, "Câble", Decimal("1.5"), "3000")])
        self.assertEqual(d.total_ht, Decimal("24500"))
        self.assertEqual(d.montant_tva, Decimal("4410"))
        self.assertEqual(d.total_ttc, Decimal("28910"))

    def test_tva_arrondie_au_franc(self):
        d = self.devis([(None, "Service", 1, "999")], tva=18)
        self.assertEqual(d.montant_tva, Decimal("180"))  # 179,82 → 180


class Facturation(OutilsVentes):
    def test_facturer_fait_sortir_le_stock(self):
        riz = self.produit("Riz", stock=10)
        d = self.devis([(riz, "Riz", 3, "15000"), (None, "Livraison", 1, "2000")])
        f = facturer_devis(d.pk)
        riz.refresh_from_db()
        self.assertEqual(riz.quantite, 7)
        self.assertEqual(f.lignes.count(), 2)
        self.assertEqual(f.total_ttc, d.total_ttc)
        self.assertTrue(f.numero.startswith(f"FAC-{date.today().year}-"))
        d.refresh_from_db()
        self.assertEqual(d.statut, Devis.FACTURE)
        self.assertEqual(Mouvement.objects.get(reference=f.numero).type, Mouvement.SORTIE)

    def test_stock_insuffisant_rien_n_est_cree(self):
        riz = self.produit("Riz", stock=2)
        d = self.devis([(riz, "Riz", 5, "15000")])
        from stock.services import StockInsuffisant
        with self.assertRaises(StockInsuffisant):
            facturer_devis(d.pk)
        self.assertFalse(Facture.objects.exists())
        d.refresh_from_db()
        self.assertEqual(d.statut, Devis.ACCEPTE)
        riz.refresh_from_db()
        self.assertEqual(riz.quantite, 2)

    def test_un_devis_ne_se_facture_qu_une_fois(self):
        d = self.devis([(None, "Service", 1, "5000")])
        facturer_devis(d.pk)
        with self.assertRaises(OperationRefusee):
            facturer_devis(d.pk)
        self.assertEqual(Facture.objects.count(), 1)

    def test_brouillon_ou_refuse_non_facturable(self):
        for statut in (Devis.BROUILLON, Devis.REFUSE):
            d = self.devis([(None, "Service", 1, "5000")], statut=statut)
            with self.assertRaises(OperationRefusee):
                facturer_devis(d.pk)

    def test_module_stock_desactive_pas_de_sortie(self):
        Module.objects.filter(code=Module.STOCK).update(actif=False)
        riz = self.produit("Riz", stock=1)
        f = facturer_devis(self.devis([(riz, "Riz", 5, "100")]).pk)
        riz.refresh_from_db()
        self.assertEqual(riz.quantite, 1)
        self.assertTrue(f.pk)


class Paiement(OutilsVentes):
    def test_payer_cree_une_seule_recette(self):
        f = facturer_devis(self.devis([(None, "Service", 1, "10000")]).pk)
        marquer_payee(f.pk)
        e = Ecriture.objects.get()
        self.assertEqual((e.type, e.montant, e.reference, e.automatique), ("recette", Decimal("11800"), f.numero, True))
        with self.assertRaises(OperationRefusee):
            marquer_payee(f.pk)
        self.assertEqual(Ecriture.objects.count(), 1)

    def test_module_compta_desactive_pas_d_ecriture(self):
        Module.objects.filter(code=Module.COMPTA).update(actif=False)
        f = facturer_devis(self.devis([(None, "Service", 1, "10000")]).pk)
        marquer_payee(f.pk)
        self.assertFalse(Ecriture.objects.exists())

    def test_annuler_remet_le_stock_et_libere_le_devis(self):
        riz = self.produit("Riz", stock=10)
        d = self.devis([(riz, "Riz", 4, "15000")])
        f = facturer_devis(d.pk)
        annuler_facture(f.pk)
        riz.refresh_from_db()
        self.assertEqual(riz.quantite, 10)
        f.refresh_from_db()
        d.refresh_from_db()
        self.assertEqual((f.statut, d.statut), (Facture.ANNULEE, Devis.ACCEPTE))
        f2 = facturer_devis(d.pk)  # le devis peut être refacturé
        self.assertNotEqual(f2.numero, f.numero)

    def test_facture_payee_ne_s_annule_pas(self):
        f = facturer_devis(self.devis([(None, "Service", 1, "1000")]).pk)
        marquer_payee(f.pk)
        with self.assertRaises(OperationRefusee):
            annuler_facture(f.pk)


class Pages(OutilsVentes):
    def test_creer_un_devis_avec_ses_lignes(self):
        client = self.client_vente()
        riz = self.produit("Riz", stock=10)
        self.connecter(self.gestionnaire)
        donnees = {"client": client.pk, "date": "2026-12-11", "valide_jusqu_au": "2027-01-10", "taux_tva": "18",
                   "notes": "", "lignes-TOTAL_FORMS": "3", "lignes-INITIAL_FORMS": "0", "lignes-MIN_NUM_FORMS": "1",
                   "lignes-MAX_NUM_FORMS": "1000",
                   "lignes-0-produit": riz.pk, "lignes-0-designation": "", "lignes-0-quantite": "2",
                   "lignes-0-prix_unitaire": "15000",
                   "lignes-1-designation": "Transport", "lignes-1-quantite": "1", "lignes-1-prix_unitaire": "3000"}
        rep = self.client.post(reverse("devis_nouveau"), donnees)
        d = Devis.objects.get()
        self.assertRedirects(rep, reverse("devis_detail", args=[d.pk]))
        self.assertEqual(d.numero, "DEV-2026-0001")
        self.assertEqual(list(d.lignes.values_list("designation", flat=True)), ["Riz", "Transport"])
        self.assertEqual(d.total_ht, Decimal("33000"))

    def test_devis_sans_ligne_refuse(self):
        self.connecter(self.gestionnaire)
        rep = self.client.post(reverse("devis_nouveau"), {
            "client": self.client_vente().pk, "date": "2026-12-11", "taux_tva": "18", "lignes-TOTAL_FORMS": "1",
            "lignes-INITIAL_FORMS": "0", "lignes-MIN_NUM_FORMS": "1", "lignes-MAX_NUM_FORMS": "1000"})
        self.assertEqual(rep.status_code, 200)
        self.assertFalse(Devis.objects.exists())

    def test_cycle_complet_par_les_boutons(self):
        riz = self.produit("Riz", stock=10)
        d = self.devis([(riz, "Riz", 2, "15000")], statut=Devis.BROUILLON)
        self.connecter(self.gestionnaire)
        self.client.post(reverse("devis_statut", args=[d.pk, "envoyer"]))
        self.client.post(reverse("devis_statut", args=[d.pk, "accepter"]))
        rep = self.client.post(reverse("devis_facturer", args=[d.pk]))
        f = Facture.objects.get()
        self.assertRedirects(rep, reverse("facture_detail", args=[f.pk]))
        self.client.post(reverse("facture_payer", args=[f.pk]))
        f.refresh_from_db()
        self.assertEqual(f.statut, Facture.PAYEE)
        self.assertContains(self.client.get(reverse("facture_imprimer", args=[f.pk])), "FACTURE")

    def test_le_lecteur_ne_peut_pas_facturer(self):
        d = self.devis([(None, "Service", 1, "1000")])
        self.connecter(self.lecteur)
        self.assertEqual(self.client.post(reverse("devis_facturer", args=[d.pk])).status_code, 403)
        self.assertFalse(Facture.objects.exists())

    def test_get_ne_change_rien(self):
        d = self.devis([(None, "Service", 1, "1000")])
        self.connecter(self.gestionnaire)
        self.assertEqual(self.client.get(reverse("devis_facturer", args=[d.pk])).status_code, 405)
        self.assertFalse(Facture.objects.exists())
