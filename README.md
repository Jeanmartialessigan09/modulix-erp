# Modulix ERP

**Un petit ERP modulaire en Django pour les PME : stock, ventes et comptabilité au même endroit.**
On n'active que les modules dont on a besoin. Chaque utilisateur a un rôle qui limite ce qu'il peut faire.

![Python](https://img.shields.io/badge/Python-3.13-3776AB?logo=python&logoColor=white)
![Django](https://img.shields.io/badge/Django-6.1-092E20?logo=django&logoColor=white)
![Tests](https://img.shields.io/badge/tests-42%20verts-15803D)
![Statut](https://img.shields.io/badge/statut-démonstration-4338CA)

![Tableau de bord](docs/captures/tableau-de-bord.png)

## Ce que fait l'application

| Module | Fonctions |
|---|---|
| **Tableau de bord** | Chiffre d'affaires du mois, factures à encaisser, valeur du stock, alertes de stock bas, trésorerie, graphique recettes / dépenses sur 6 mois, factures en retard, derniers mouvements |
| **Produits et stock** | Fiches produits (référence automatique `PRD-0001`), entrées, sorties, inventaires avec écart, historique complet, alerte quand le stock passe sous le seuil |
| **Ventes** | Clients, devis avec lignes (le prix se remplit en choisissant un produit), suivi brouillon → envoyé → accepté / refusé, transformation en facture, facture imprimable ou enregistrable en PDF |
| **Comptabilité simple** | Recettes et dépenses par catégorie, résultat du mois, trésorerie, navigation de mois en mois |
| **Modules activables** | L'administrateur active ou désactive chaque module ; un module désactivé disparaît du menu sans perdre ses données |
| **Utilisateurs et rôles** | Administrateur (tout), Gestionnaire (consulter et modifier), Lecture seule (consulter) |

### Les modules travaillent ensemble

- **Facturer un devis** fait sortir les produits du stock (si le module Stock est actif). S'il manque du stock, **rien n'est créé** : ni facture, ni sortie.
- **Marquer une facture payée** crée la recette dans la comptabilité, **une seule fois** (contrainte d'unicité en base).
- **Annuler une facture** remet les produits en stock et rend le devis à nouveau facturable.

| Devis | Facture imprimable |
|---|---|
| ![Devis](docs/captures/devis.png) | ![Facture](docs/captures/facture-imprimable.png) |

| Produits | Recettes et dépenses |
|---|---|
| ![Produits](docs/captures/produits.png) | ![Comptabilité](docs/captures/comptabilite.png) |

| Modules activables | Utilisateurs et rôles |
|---|---|
| ![Modules](docs/captures/modules.png) | ![Rôles](docs/captures/utilisateurs.png) |

## Points techniques

- **Le stock ne se modifie jamais directement** : toute variation passe par `stock/services.py → enregistrer_mouvement()`, qui verrouille la ligne du produit (`select_for_update`), refuse une sortie supérieure au stock et garde la quantité avant / après de chaque mouvement.
- **Numérotation sans doublon** des devis et factures (`DEV-2026-0001`, `FAC-2026-0001`) grâce à un compteur verrouillé, même avec plusieurs utilisateurs en même temps.
- **Opérations atomiques** : facturer, payer et annuler sont dans une transaction ; une erreur annule tout.
- **Contrôle d'accès centralisé** : le décorateur `module_requis(code, ecriture=True)` vérifie la connexion, l'activation du module et le rôle ; les actions qui modifient n'acceptent que des requêtes POST protégées par CSRF.
- **On garde toujours un administrateur** : impossible de rétrograder ou désactiver le dernier.
- **Réglages hors du code** (`python-decouple`) : clé secrète, base de données, devise, TVA par défaut et nom de l'entreprise se règlent dans `.env`. En production (`DEBUG=False`) : cookies sécurisés, HTTPS et HSTS activés, et le site refuse de démarrer sans clé secrète.
- **SQLite ou PostgreSQL** : SQLite par défaut, PostgreSQL dès que `DB_NAME` est renseigné.
- **Interface sans framework CSS** : une feuille de style (`static/modulix/modulix.css`), police du système, utilisable sur téléphone.

```
core/      tableau de bord, modules, rôles, utilisateurs, compteur, commande donnees_demo
stock/     produits, mouvements, services de stock
ventes/    clients, devis, factures, services de facturation
compta/    écritures (recettes / dépenses), totaux
templates/ pages HTML (Django templates)
```

## Essayer en local

```bash
git clone https://github.com/Jeanmartialessigan09/modulix-erp.git
cd modulix-erp
python -m venv venv
venv\Scripts\activate          # Windows  (Linux / macOS : source venv/bin/activate)
pip install -r requirements.txt
copy .env.exemple .env         # Linux / macOS : cp .env.exemple .env
python manage.py migrate
python manage.py donnees_demo  # entreprise de démonstration, affiche le mot de passe une seule fois
python manage.py runserver
```

Puis ouvrir http://127.0.0.1:8000 et se connecter avec `demo-admin`, `demo-gestion` ou `demo-lecture` pour voir la différence entre les rôles.

Lancer les tests :

```bash
python manage.py test
```

## Méthode de travail

Projet développé en **développement assisté par l'IA** (Claude, d'Anthropic) : je définis le besoin et les règles métier, l'IA m'aide à concevoir, écrire le code et les tests ; je relis, je teste dans le navigateur et je valide chaque étape. Les 42 tests automatisés couvrent les rôles, l'activation des modules, les mouvements de stock, la facturation (stock insuffisant, double facturation, annulation), les paiements et la comptabilité.

## Auteur

**Jean Martial ESSIGAN** · développeur web Django · [profil GitHub](https://github.com/Jeanmartialessigan09)
