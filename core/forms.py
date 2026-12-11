from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import Group

from .roles import ROLES

User = get_user_model()
CHOIX_ROLES = [(r, r) for r in ROLES]


class NouvelUtilisateurForm(UserCreationForm):
    role = forms.ChoiceField(label="Rôle", choices=CHOIX_ROLES, initial=ROLES[1])

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ["username", "first_name", "last_name", "email"]

    def save(self, commit=True):
        user = super().save(commit=commit)
        if commit:
            definir_role(user, self.cleaned_data["role"])
        return user


class RoleForm(forms.Form):
    role = forms.ChoiceField(label="Rôle", choices=CHOIX_ROLES)
    actif = forms.BooleanField(label="Compte actif", required=False)


def definir_role(user, nom_role):
    user.groups.remove(*Group.objects.filter(name__in=ROLES))
    user.groups.add(Group.objects.get(name=nom_role))
