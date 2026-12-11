from datetime import date
from decimal import Decimal

from django.urls import reverse

from compta.models import Ecriture
from core.outils_tests import BaseTest


class Journal(BaseTest):
    def ecriture(self, type_, montant, jour=date(2026, 12, 5), **kw):
        return Ecriture.objects.create(date=jour, libelle="Essai", type=type_, montant=Decimal(montant), **kw)

    def test_totaux_et_solde(self):
        self.ecriture("recette", "50000")
        self.ecriture("depense", "12000")
        self.ecriture("depense", "3000", jour=date(2026, 11, 20))
        t = Ecriture.totaux(Ecriture.objects.all())
        self.assertEqual((t["recettes"], t["depenses"], t["solde"]), (50000, 15000, 35000))

    def test_journal_du_mois(self):
        self.ecriture("recette", "50000")
        self.ecriture("depense", "3000", jour=date(2026, 11, 20))
        self.connecter(self.lecteur)
        rep = self.client.get(reverse("journal") + "?mois=2026-12")
        self.assertEqual(rep.context["totaux_mois"]["solde"], 50000)
        self.assertEqual(rep.context["tresorerie"]["solde"], 47000)
        self.assertEqual(self.client.get(reverse("journal") + "?mois=n-importe").status_code, 200)

    def test_ajouter_une_depense(self):
        self.connecter(self.gestionnaire)
        self.client.post(reverse("ecriture_nouvelle"), {"date": "2026-12-10", "type": "depense", "categorie": "loyer",
                                                         "libelle": "Loyer décembre", "montant": "75000"})
        e = Ecriture.objects.get()
        self.assertEqual((e.libelle, e.auteur), ("Loyer décembre", self.gestionnaire))

    def test_montant_nul_refuse(self):
        self.connecter(self.gestionnaire)
        self.client.post(reverse("ecriture_nouvelle"), {"date": "2026-12-10", "type": "depense", "categorie": "autre",
                                                         "libelle": "Rien", "montant": "0"})
        self.assertFalse(Ecriture.objects.exists())

    def test_ecriture_automatique_protegee(self):
        auto = self.ecriture("recette", "1000", automatique=True, reference="FAC-2026-0001")
        manuelle = self.ecriture("depense", "500")
        self.connecter(self.gestionnaire)
        self.client.post(reverse("ecriture_supprimer", args=[auto.pk]))
        self.client.post(reverse("ecriture_supprimer", args=[manuelle.pk]))
        self.assertEqual(list(Ecriture.objects.values_list("pk", flat=True)), [auto.pk])
