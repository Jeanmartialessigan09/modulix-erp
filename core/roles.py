"""Rôles des utilisateurs, portés par les groupes Django.

- Administrateur : tout, y compris les modules et les utilisateurs.
- Gestionnaire : consulter, créer et modifier les données des modules.
- Lecture seule : consulter seulement.
"""
ADMIN, GESTIONNAIRE, LECTURE = "Administrateur", "Gestionnaire", "Lecture seule"
ROLES = [ADMIN, GESTIONNAIRE, LECTURE]


def role(user):
    if not user.is_authenticated or not user.is_active:
        return None
    if user.is_superuser:
        return ADMIN
    noms = set(user.groups.values_list("name", flat=True))
    for r in ROLES:
        if r in noms:
            return r
    return LECTURE


def est_admin(user):
    return role(user) == ADMIN


def peut_modifier(user):
    return role(user) in (ADMIN, GESTIONNAIRE)
