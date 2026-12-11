from django.conf import settings

from .models import Module
from .roles import est_admin, peut_modifier, role


def modulix(request):
    """Variables disponibles dans toutes les pages."""
    ctx = {"devise": settings.MODULIX_DEVISE, "entreprise": settings.MODULIX_ENTREPRISE}
    user = getattr(request, "user", None)
    if user is not None and user.is_authenticated:
        ctx.update(modules_actifs=Module.codes_actifs(), mon_role=role(user), je_modifie=peut_modifier(user),
                   je_suis_admin=est_admin(user))
    return ctx
