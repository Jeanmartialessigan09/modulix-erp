from decimal import ROUND_HALF_UP, Decimal

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from stock.models import Produit

ZERO = Decimal("0")


def arrondi(valeur):
    return Decimal(valeur).quantize(Decimal("1"), rounding=ROUND_HALF_UP)


class Client(models.Model):
    nom = models.CharField("Nom ou raison sociale", max_length=150)
    telephone = models.CharField("Téléphone", max_length=30, blank=True)
    email = models.EmailField("E-mail", blank=True)
    adresse = models.CharField(max_length=200, blank=True)
    cree_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["nom"]

    def __str__(self):
        return self.nom


class DocumentVente(models.Model):
    """Base commune des devis et des factures : client, date, TVA et totaux calculés à partir des lignes."""

    numero = models.CharField("Numéro", max_length=20, unique=True, editable=False)
    client = models.ForeignKey(Client, on_delete=models.PROTECT)
    date = models.DateField()
    taux_tva = models.PositiveSmallIntegerField("TVA (%)", default=18, validators=[MaxValueValidator(100)])
    notes = models.TextField(blank=True)
    auteur = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                               related_name="+")
    cree_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        abstract = True
        ordering = ["-date", "-id"]

    def __str__(self):
        return f"{self.numero} · {self.client}"

    @property
    def total_ht(self):
        return sum((ligne.total for ligne in self.lignes.all()), ZERO)

    @property
    def montant_tva(self):
        return arrondi(self.total_ht * self.taux_tva / 100)

    @property
    def total_ttc(self):
        return self.total_ht + self.montant_tva


class LigneBase(models.Model):
    produit = models.ForeignKey(Produit, null=True, blank=True, on_delete=models.PROTECT,
                                help_text="Facultatif : une ligne liée à un produit fait sortir le stock à la facturation.")
    designation = models.CharField("Désignation", max_length=200)
    quantite = models.DecimalField("Quantité", max_digits=12, decimal_places=2,
                                   validators=[MinValueValidator(Decimal("0.01"))])
    prix_unitaire = models.DecimalField("Prix unitaire HT", max_digits=12, decimal_places=2,
                                        validators=[MinValueValidator(ZERO)])

    class Meta:
        abstract = True
        ordering = ["id"]

    @property
    def total(self):
        return arrondi(self.quantite * self.prix_unitaire)


class Devis(DocumentVente):
    BROUILLON, ENVOYE, ACCEPTE, REFUSE, FACTURE = "brouillon", "envoye", "accepte", "refuse", "facture"
    STATUTS = [(BROUILLON, "Brouillon"), (ENVOYE, "Envoyé"), (ACCEPTE, "Accepté"), (REFUSE, "Refusé"),
               (FACTURE, "Facturé")]

    valide_jusqu_au = models.DateField("Valable jusqu'au", null=True, blank=True)
    statut = models.CharField(max_length=10, choices=STATUTS, default=BROUILLON)

    class Meta(DocumentVente.Meta):
        verbose_name_plural = "devis"

    @property
    def modifiable(self):
        return self.statut in (self.BROUILLON, self.ENVOYE)

    @property
    def facturable(self):
        return self.statut in (self.ENVOYE, self.ACCEPTE) and self.lignes.exists()


class LigneDevis(LigneBase):
    devis = models.ForeignKey(Devis, on_delete=models.CASCADE, related_name="lignes")


class Facture(DocumentVente):
    A_PAYER, PAYEE, ANNULEE = "a_payer", "payee", "annulee"
    STATUTS = [(A_PAYER, "À payer"), (PAYEE, "Payée"), (ANNULEE, "Annulée")]

    devis = models.OneToOneField(Devis, null=True, blank=True, on_delete=models.PROTECT, related_name="facture")
    echeance = models.DateField("Échéance", null=True, blank=True)
    statut = models.CharField(max_length=10, choices=STATUTS, default=A_PAYER)
    payee_le = models.DateField("Payée le", null=True, blank=True)

    @property
    def en_retard(self):
        from django.utils import timezone
        return self.statut == self.A_PAYER and self.echeance is not None and self.echeance < timezone.localdate()


class LigneFacture(LigneBase):
    facture = models.ForeignKey(Facture, on_delete=models.CASCADE, related_name="lignes")
