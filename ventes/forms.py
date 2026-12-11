from django import forms
from django.conf import settings
from django.utils import timezone

from stock.models import Produit

from .models import Client, Devis, LigneDevis


class ClientForm(forms.ModelForm):
    class Meta:
        model = Client
        fields = ["nom", "telephone", "email", "adresse"]


class DevisForm(forms.ModelForm):
    class Meta:
        model = Devis
        fields = ["client", "date", "valide_jusqu_au", "taux_tva", "notes"]
        widgets = {"date": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
                   "valide_jusqu_au": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
                   "notes": forms.Textarea(attrs={"rows": 2})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if not self.instance.pk:
            self.initial.setdefault("date", timezone.localdate())
            self.initial.setdefault("valide_jusqu_au", timezone.localdate() + timezone.timedelta(days=30))
            self.initial.setdefault("taux_tva", settings.MODULIX_TVA_DEFAUT)

    def clean(self):
        d = super().clean()
        if d.get("date") and d.get("valide_jusqu_au") and d["valide_jusqu_au"] < d["date"]:
            self.add_error("valide_jusqu_au", "La date de validité doit suivre la date du devis.")
        return d


class LigneDevisForm(forms.ModelForm):
    class Meta:
        model = LigneDevis
        fields = ["produit", "designation", "quantite", "prix_unitaire"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["produit"].queryset = Produit.objects.filter(actif=True)
        self.fields["designation"].required = False

    def clean(self):
        d = super().clean()
        if d.get("produit") and not d.get("designation"):
            d["designation"] = d["produit"].nom
        if not d.get("DELETE") and not d.get("designation") and self.has_changed():
            self.add_error("designation", "Indiquez une désignation ou choisissez un produit.")
        return d


LignesDevis = forms.inlineformset_factory(Devis, LigneDevis, form=LigneDevisForm, extra=3, can_delete=True,
                                          min_num=1, validate_min=True)
