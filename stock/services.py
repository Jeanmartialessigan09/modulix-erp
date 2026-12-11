"""Règles du stock. Toute variation de quantité passe par `enregistrer_mouvement` (jamais d'écriture directe)."""
from decimal import Decimal

from django.db import transaction

from core.models import Compteur

from .models import Mouvement, Produit


class StockInsuffisant(Exception):
    def __init__(self, produit, demande):
        self.produit, self.demande = produit, demande
        super().__init__(f"Stock insuffisant pour {produit.nom} : {produit.quantite} disponible(s), "
                         f"{demande} demandé(s).")


def nouvelle_reference():
    return f"PRD-{Compteur.suivant('produit'):04d}"


@transaction.atomic
def enregistrer_mouvement(produit_id, type, quantite, auteur=None, motif="", reference=""):
    """Verrouille le produit, contrôle la quantité, met le stock à jour et garde l'historique."""
    quantite = Decimal(quantite)
    if quantite < 0 or (type != Mouvement.INVENTAIRE and quantite == 0):
        raise ValueError("La quantité doit être positive.")
    produit = Produit.objects.select_for_update().get(pk=produit_id)
    avant = produit.quantite
    if type == Mouvement.ENTREE:
        apres = avant + quantite
    elif type == Mouvement.SORTIE:
        if quantite > avant:
            raise StockInsuffisant(produit, quantite)
        apres = avant - quantite
    elif type == Mouvement.INVENTAIRE:
        apres = quantite
    else:
        raise ValueError("Type de mouvement inconnu.")
    produit.quantite = apres
    produit.save(update_fields=["quantite"])
    return Mouvement.objects.create(produit=produit, type=type, quantite=quantite, quantite_avant=avant,
                                    quantite_apres=apres, motif=motif[:200], reference=reference[:40], auteur=auteur)
