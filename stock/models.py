from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models


class Produit(models.Model):
    UNITES = [("piece", "pièce"), ("kg", "kg"), ("litre", "litre"), ("metre", "mètre"), ("carton", "carton"),
              ("sac", "sac"), ("lot", "lot")]

    reference = models.CharField("Référence", max_length=30, unique=True, blank=True,
                                 help_text="Laissez vide pour une référence automatique (PRD-0001).")
    nom = models.CharField(max_length=120)
    unite = models.CharField("Unité", max_length=10, choices=UNITES, default="piece")
    prix_vente = models.DecimalField("Prix de vente", max_digits=12, decimal_places=2,
                                     validators=[MinValueValidator(Decimal("0"))])
    prix_achat = models.DecimalField("Prix d'achat", max_digits=12, decimal_places=2, default=0,
                                     validators=[MinValueValidator(Decimal("0"))])
    quantite = models.DecimalField("Quantité en stock", max_digits=12, decimal_places=2, default=0, editable=False)
    seuil_alerte = models.DecimalField("Seuil d'alerte", max_digits=12, decimal_places=2, default=5,
                                       validators=[MinValueValidator(Decimal("0"))],
                                       help_text="Une alerte apparaît quand le stock descend à ce niveau ou en dessous.")
    actif = models.BooleanField(default=True)
    cree_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["nom"]

    def __str__(self):
        return f"{self.reference} · {self.nom}"

    @property
    def en_alerte(self):
        return self.actif and self.quantite <= self.seuil_alerte

    @property
    def valeur_stock(self):
        return self.quantite * self.prix_achat


class Mouvement(models.Model):
    ENTREE, SORTIE, INVENTAIRE = "entree", "sortie", "inventaire"
    TYPES = [(ENTREE, "Entrée"), (SORTIE, "Sortie"), (INVENTAIRE, "Inventaire")]

    produit = models.ForeignKey(Produit, on_delete=models.PROTECT, related_name="mouvements")
    type = models.CharField(max_length=12, choices=TYPES)
    quantite = models.DecimalField(max_digits=12, decimal_places=2,
                                   help_text="Entrée / sortie : quantité déplacée. Inventaire : quantité comptée.")
    quantite_avant = models.DecimalField(max_digits=12, decimal_places=2)
    quantite_apres = models.DecimalField(max_digits=12, decimal_places=2)
    motif = models.CharField(max_length=200, blank=True)
    reference = models.CharField(max_length=40, blank=True, help_text="Document lié (ex. FAC-2026-0001).")
    auteur = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    date = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-date", "-id"]

    def __str__(self):
        return f"{self.get_type_display()} {self.quantite} · {self.produit.nom}"

    @property
    def ecart(self):
        return self.quantite_apres - self.quantite_avant
