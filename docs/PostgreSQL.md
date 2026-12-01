# Passer à PostgreSQL

SQLite a servi pour démarrer sans rien installer. Il tient mal dès que
plusieurs personnes écrivent en même temps : la base entière se verrouille le
temps d'une écriture. Avec quatre curateurs et un commercial qui saisissent
ensemble, c'est le premier mur qu'on rencontre. PostgreSQL verrouille la ligne,
pas la base.

Le code est déjà prêt : il choisit PostgreSQL dès que `DB_NAME` est renseigné,
SQLite sinon. Il n'y a rien à modifier dans les fichiers Python.

---

## 1. Installer PostgreSQL (Windows)

Téléchargez l'installeur EDB depuis `postgresql.org/download/windows`, version
16 ou 17. Pendant l'installation :

- **Mot de passe du superutilisateur `postgres`** : notez-le, il ne se récupère
  pas. C'est le mot de passe d'administration de toutes les bases.
- **Port** : 5432, laissez tel quel.
- **Locale** : `French, Madagascar` si proposée, sinon `C`.
- Composants : gardez pgAdmin 4, il sert à regarder la base sans ligne de
  commande.

## 2. Créer la base et son compte

Ouvrez **SQL Shell (psql)** dans le menu Démarrer. Validez les quatre premières
questions par Entrée, puis saisissez le mot de passe `postgres`. Collez :

```sql
CREATE ROLE fofifa LOGIN PASSWORD 'un-mot-de-passe-solide';
CREATE DATABASE banque_genes OWNER fofifa ENCODING 'UTF8';
ALTER ROLE fofifa CREATEDB;
```

La troisième ligne n'est utile que pour lancer les tests : Django crée alors une
base temporaire. Sur le serveur de production, vous pouvez vous en passer.

## 3. Renseigner le fichier .env

Copiez `.env.example` en `.env` à la racine du projet si ce n'est pas déjà
fait, puis **enlevez le `#` devant les cinq lignes `DB_`** et renseignez le mot
de passe choisi à l'étape 2 :

```
DB_NAME=banque_genes
DB_USER=fofifa
DB_PASSWORD=un-mot-de-passe-solide
DB_HOST=localhost
DB_PORT=5432
```

Le projet lit ce fichier au démarrage. **Dès que `DB_NAME` y figure, l'application
parle à PostgreSQL** — c'est la bascule, il n'y a rien d'autre à changer.

Le `.env` contient un mot de passe : il est dans `.gitignore`, ne le mettez
jamais dans un dépôt ni dans un courriel.

## 4. Créer les tables

```
pip install -r requirements.txt
python manage.py migrate
```

Si vous repartez de zéro, c'est fini : créez un compte avec
`python manage.py createsuperuser` et connectez-vous.

## 5. Transférer les données existantes

À faire seulement si votre base SQLite contient du vrai travail.

**Avec l'ancienne base** — remettez temporairement un `#` devant la ligne
`DB_NAME` pour revenir à SQLite, puis exportez :

```
python manage.py dumpdata --exclude contenttypes --exclude auth.permission ^
  --exclude admin.logentry --exclude sessions.session ^
  --indent 2 --output sauvegarde.json
```

Les quatre exclusions sont indispensables : ces tables sont recréées par
`migrate`, et les réimporter provoque des conflits de clés.

**Vers la nouvelle** — remettez `.env` en place, puis :

```
python manage.py migrate
python manage.py loaddata sauvegarde.json
```

Copiez enfin le dossier `media/` tel quel : les photos et les fichiers importés
sont sur le disque, pas dans la base.

Vérifiez avec `python manage.py shell` :

```python
from apps.conservation.models import Accession, Lot
Accession.objects.count(), Lot.objects.count()
```

Les nombres doivent correspondre à ceux d'avant. Essayé ici sur 245 objets :
transfert conforme, numérotation automatique correctement reprise derrière le
dernier identifiant.

## 6. Vérifier

```
python manage.py test
```

Les 114 tests passent sur PostgreSQL comme sur SQLite. Si vous obtenez
`permission denied to create database`, c'est que la ligne `ALTER ROLE ...
CREATEDB` de l'étape 2 a été oubliée.

## 7. Sauvegarder

Une base de gènes sans sauvegarde, c'est un classeur unique posé sur un bureau.
Le script `outils/sauvegarder.bat` produit un fichier daté et efface ceux de
plus de 30 jours.

Pour l'automatiser : Planificateur de tâches Windows → Créer une tâche de base →
tous les jours à 19 h → Démarrer un programme → `D:\banque_genes\outils\sauvegarder.bat`.

**Une sauvegarde sur le même disque ne protège de rien.** Copiez le dossier
`sauvegardes\` chaque semaine sur un disque externe ou un autre serveur, et
testez une restauration une fois par an :

```
createdb -U postgres essai_restauration
psql -U postgres -d essai_restauration -f sauvegardes\banque_genes_2026-11-19.sql
```

Une sauvegarde qu'on n'a jamais restaurée n'est pas une sauvegarde.

---

## Si la connexion échoue

`connection refused` — le service PostgreSQL ne tourne pas. Services Windows →
`postgresql-x64-16` → Démarrer.

`password authentication failed` — le mot de passe du `.env` ne correspond pas à
celui du rôle. Pour le remettre : `ALTER ROLE fofifa PASSWORD 'nouveau';` dans
psql, en superutilisateur.

`database "banque_genes" does not exist` — l'étape 2 n'a pas abouti.

`no such table` après la bascule — PostgreSQL est bien connecté mais vide :
il manque `python manage.py migrate`.
