from decimal import Decimal, InvalidOperation

from django import template
from django.conf import settings
from django.utils.html import format_html

register = template.Library()


def _espaces(n):
    return f"{n:,}".replace(",", " ")


@register.filter
def montant(valeur):
    """1234567.5 → « 1 234 568 FCFA » (arrondi au franc, espace fine insécable)."""
    try:
        d = Decimal(valeur or 0).quantize(Decimal("1"))
    except (InvalidOperation, TypeError, ValueError):
        return valeur
    return f"{_espaces(int(d))} {settings.MODULIX_DEVISE}"


@register.filter
def quantite(valeur):
    """12.00 → « 12 », 2.50 → « 2,5 »."""
    try:
        d = Decimal(valeur or 0).normalize()
    except (InvalidOperation, TypeError, ValueError):
        return valeur
    if d == d.to_integral():
        return _espaces(int(d))
    return f"{d:f}".replace(".", ",")


@register.filter
def montant_carte(valeur):
    """Pour les grands chiffres des cartes : le nombre en gros, la devise en petit."""
    texte = montant(valeur)
    if not isinstance(texte, str) or not texte.endswith(settings.MODULIX_DEVISE):
        return texte
    nombre = texte[: -len(settings.MODULIX_DEVISE)].strip()
    return format_html('{} <small class="devise">{}</small>', nombre, settings.MODULIX_DEVISE)
