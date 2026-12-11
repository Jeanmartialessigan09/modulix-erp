from django.db import models, transaction


class Module(models.Model):
    """Un module de l'ERP qu'un administrateur peut activer ou désactiver (stock, ventes, comptabilité)."""

    STOCK, VENTES, COMPTA = "stock", "ventes", "compta"
    CODES = [(STOCK, "Produits et stock"), (VENTES, "Ventes"), (COMPTA, "Comptabilité")]

    code = models.CharField(max_length=20, unique=True, choices=CODES)
    nom = models.CharField(max_length=60)
    description = models.CharField(max_length=200, blank=True)
    actif = models.BooleanField(default=True)
    ordre = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["ordre"]

    def __str__(self):
        return self.nom

    @classmethod
    def est_actif(cls, code):
        return cls.objects.filter(code=code, actif=True).exists()

    @classmethod
    def codes_actifs(cls):
        return set(cls.objects.filter(actif=True).values_list("code", flat=True))


class Compteur(models.Model):
    """Numérotation sans trou ni doublon des documents (DEV-2026-0001, FAC-2026-0001, PRD-0001…)."""

    cle = models.CharField(max_length=30, unique=True)
    valeur = models.PositiveIntegerField(default=0)

    def __str__(self):
        return f"{self.cle} = {self.valeur}"

    @classmethod
    def suivant(cls, cle):
        """Le compteur reste verrouillé jusqu'à la fin de la transaction appelante (pas de doublon)."""
        with transaction.atomic():
            cls.objects.get_or_create(cle=cle)
            compteur = cls.objects.select_for_update().get(cle=cle)
            compteur.valeur += 1
            compteur.save(update_fields=["valeur"])
            return compteur.valeur
