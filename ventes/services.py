"""Règles des ventes : numérotation, passage du devis à la facture, paiement et annulation.

Les modules sont reliés entre eux : facturer fait sortir le stock (module Stock actif), encaisser une facture crée
une recette (module Comptabilité actif). Chaque opération se fait d'un bloc : si une étape échoue, rien n'est gardé.
"""
from django.db import transaction
from django.utils import timezone

from compta.models import Ecriture
from core.models import Compteur, Module
from stock.models import Mouvement
from stock.services import enregistrer_mouvement

from .models import Devis, Facture, LigneFacture


class OperationRefusee(Exception):
    pass


def numero(prefixe, jour=None):
    annee = (jour or timezone.localdate()).year
    return f"{prefixe}-{annee}-{Compteur.suivant(f'{prefixe}-{annee}'):04d}"


@transaction.atomic
def facturer_devis(devis_id, auteur=None):
    devis = Devis.objects.select_for_update().get(pk=devis_id)
    if devis.statut == Devis.FACTURE:
        raise OperationRefusee("Ce devis a déjà été facturé.")
    if not devis.facturable:
        raise OperationRefusee("Seul un devis envoyé ou accepté, avec au moins une ligne, peut être facturé.")
    aujourd_hui = timezone.localdate()
    facture = Facture.objects.create(numero=numero("FAC", aujourd_hui), client=devis.client, date=aujourd_hui,
                                     echeance=aujourd_hui + timezone.timedelta(days=30), taux_tva=devis.taux_tva,
                                     notes=devis.notes, devis=devis, auteur=auteur)
    sortir_stock = Module.est_actif(Module.STOCK)
    for ligne in devis.lignes.all():
        LigneFacture.objects.create(facture=facture, produit=ligne.produit, designation=ligne.designation,
                                    quantite=ligne.quantite, prix_unitaire=ligne.prix_unitaire)
        if sortir_stock and ligne.produit_id:
            # StockInsuffisant annule toute l'opération (facture comprise)
            enregistrer_mouvement(ligne.produit_id, Mouvement.SORTIE, ligne.quantite, auteur=auteur,
                                  motif=f"Vente {facture.numero}", reference=facture.numero)
    devis.statut = Devis.FACTURE
    devis.save(update_fields=["statut"])
    return facture


@transaction.atomic
def marquer_payee(facture_id, auteur=None, jour=None):
    facture = Facture.objects.select_for_update().get(pk=facture_id)
    if facture.statut != Facture.A_PAYER:
        raise OperationRefusee("Seule une facture à payer peut être encaissée.")
    facture.statut = Facture.PAYEE
    facture.payee_le = jour or timezone.localdate()
    facture.save(update_fields=["statut", "payee_le"])
    if Module.est_actif(Module.COMPTA):
        Ecriture.objects.create(date=facture.payee_le, libelle=f"Paiement facture {facture.numero} · {facture.client}",
                                type=Ecriture.RECETTE, categorie="vente", montant=facture.total_ttc,
                                reference=facture.numero, automatique=True, auteur=auteur)
    return facture


@transaction.atomic
def annuler_facture(facture_id, auteur=None):
    """Une facture non payée peut être annulée : le stock sorti revient, le devis redevient « accepté »."""
    facture = Facture.objects.select_for_update().get(pk=facture_id)
    if facture.statut != Facture.A_PAYER:
        raise OperationRefusee("Seule une facture à payer peut être annulée.")
    for mvt in Mouvement.objects.filter(reference=facture.numero, type=Mouvement.SORTIE):
        enregistrer_mouvement(mvt.produit_id, Mouvement.ENTREE, mvt.quantite, auteur=auteur,
                              motif=f"Annulation {facture.numero}", reference=facture.numero)
    facture.statut = Facture.ANNULEE
    facture.save(update_fields=["statut"])
    if facture.devis_id:
        Devis.objects.filter(pk=facture.devis_id).update(statut=Devis.ACCEPTE)
        Facture.objects.filter(pk=facture.pk).update(devis=None)
    return facture
