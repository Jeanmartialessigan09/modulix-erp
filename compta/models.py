from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q, Sum


class Ecriture(models.Model):
    RECETTE, DEPENSE = "recette", "depense"
    TYPES = [(RECETTE, "Recette"), (DEPENSE, "Dépense")]
    CATEGORIES = [("vente", "Vente"), ("achat", "Achat de marchandises"), ("salaire", "Salaires"),
                  ("loyer", "Loyer"), ("transport", "Transport"), ("services", "Services et abonnements"),
                  ("impots", "Impôts et taxes"), ("autre", "Autre")]

    date = models.DateField()
    libelle = models.CharField("Libellé", max_length=150)
    type = models.CharField(max_length=10, choices=TYPES)
    categorie = models.CharField("Catégorie", max_length=12, choices=CATEGORIES, default="autre")
    montant = models.DecimalField(max_digits=14, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))])
    reference = models.CharField(max_length=40, blank=True, help_text="Document lié (ex. FAC-2026-0001).")
    automatique = models.BooleanField(default=False, editable=False,
                                      help_text="Créée par l'ERP (facture payée) : ne se supprime pas à la main.")
    auteur = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    cree_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-date", "-id"]
        constraints = [
            models.UniqueConstraint(fields=["reference"], condition=Q(automatique=True) & ~Q(reference=""),
                                    name="une_ecriture_auto_par_document"),
        ]

    def __str__(self):
        return f"{self.date:%d/%m/%Y} · {self.libelle}"

    @staticmethod
    def totaux(qs):
        t = qs.aggregate(recettes=Sum("montant", filter=Q(type="recette")),
                         depenses=Sum("montant", filter=Q(type="depense")))
        recettes, depenses = t["recettes"] or Decimal(0), t["depenses"] or Decimal(0)
        return {"recettes": recettes, "depenses": depenses, "solde": recettes - depenses}
