"""Contrôle d'accès des vues : connexion, module activé, droit d'écriture, administration."""
from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import render

from .models import Module
from .roles import est_admin, peut_modifier


def module_requis(code, ecriture=False):
    """La vue n'est ouverte que si le module est activé ; `ecriture=True` la réserve aux gestionnaires et admins."""
    def decorateur(vue):
        @login_required
        @wraps(vue)
        def enveloppe(request, *args, **kwargs):
            if not Module.est_actif(code):
                return render(request, "core/module_desactive.html", {"code": code}, status=404)
            if ecriture and not peut_modifier(request.user):
                raise PermissionDenied("Votre rôle ne permet pas de modifier ces données.")
            return vue(request, *args, **kwargs)
        return enveloppe
    return decorateur


def admin_requis(vue):
    @login_required
    @wraps(vue)
    def enveloppe(request, *args, **kwargs):
        if not est_admin(request.user):
            raise PermissionDenied("Réservé aux administrateurs.")
        return vue(request, *args, **kwargs)
    return enveloppe
