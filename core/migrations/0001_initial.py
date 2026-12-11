from django.db import migrations, models

MODULES = [
    ("stock", "Produits et stock", "Articles, entrées, sorties, inventaires et alertes de stock bas.", 1),
    ("ventes", "Ventes", "Clients, devis et factures imprimables.", 2),
    ("compta", "Comptabilité", "Recettes, dépenses et solde de trésorerie.", 3),
]
ROLES = ["Administrateur", "Gestionnaire", "Lecture seule"]


def creer_donnees(apps, schema_editor):
    Module = apps.get_model("core", "Module")
    Group = apps.get_model("auth", "Group")
    for code, nom, description, ordre in MODULES:
        Module.objects.get_or_create(code=code, defaults={"nom": nom, "description": description, "ordre": ordre})
    for nom in ROLES:
        Group.objects.get_or_create(name=nom)


class Migration(migrations.Migration):
    initial = True
    dependencies = [("auth", "0012_alter_user_first_name_max_length")]

    operations = [
        migrations.CreateModel(
            name="Compteur",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("cle", models.CharField(max_length=30, unique=True)),
                ("valeur", models.PositiveIntegerField(default=0)),
            ],
        ),
        migrations.CreateModel(
            name="Module",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("code", models.CharField(choices=[("stock", "Produits et stock"), ("ventes", "Ventes"),
                                                   ("compta", "Comptabilité")], max_length=20, unique=True)),
                ("nom", models.CharField(max_length=60)),
                ("description", models.CharField(blank=True, max_length=200)),
                ("actif", models.BooleanField(default=True)),
                ("ordre", models.PositiveSmallIntegerField(default=0)),
            ],
            options={"ordering": ["ordre"]},
        ),
        migrations.RunPython(creer_donnees, migrations.RunPython.noop),
    ]
