from decimal import Decimal

from django import forms

from .models import Mouvement, Produit


class ProduitForm(forms.ModelForm):
    quantite_initiale = forms.DecimalField(label="Quantité de départ", min_value=0, required=False, initial=0,
                                           decimal_places=2, help_text="Enregistrée comme une première entrée en stock.")

    class Meta:
        model = Produit
        fields = ["reference", "nom", "unite", "prix_vente", "prix_achat", "seuil_alerte", "actif"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk:
            del self.fields["quantite_initiale"]  # ensuite, le stock ne bouge que par des mouvements

    def clean_reference(self):
        ref = (self.cleaned_data.get("reference") or "").strip().upper()
        if ref and Produit.objects.filter(reference=ref).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError("Cette référence est déjà utilisée.")
        return ref


class MouvementForm(forms.Form):
    produit = forms.ModelChoiceField(queryset=Produit.objects.filter(actif=True))
    type = forms.ChoiceField(choices=[(Mouvement.ENTREE, "Entrée (réception, achat)"),
                                      (Mouvement.SORTIE, "Sortie (vente, perte, usage)")])
    quantite = forms.DecimalField(label="Quantité", min_value=Decimal("0.01"), decimal_places=2)
    motif = forms.CharField(max_length=200, required=False)


class InventaireForm(forms.Form):
    quantite = forms.DecimalField(label="Quantité comptée", min_value=0, decimal_places=2)
    motif = forms.CharField(max_length=200, required=False, initial="Inventaire")
