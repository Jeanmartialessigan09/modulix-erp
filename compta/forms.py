from django import forms
from django.utils import timezone

from .models import Ecriture


class EcritureForm(forms.ModelForm):
    class Meta:
        model = Ecriture
        fields = ["date", "type", "categorie", "libelle", "montant", "reference"]
        widgets = {"date": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.initial.setdefault("date", timezone.localdate())
