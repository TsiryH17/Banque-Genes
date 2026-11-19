# Banque de gènes FOFIFA — backend

API et back office de la plateforme de gestion de la banque de gènes du FOFIFA.
Ce dépôt couvre la conservation (accessions, stocks, viabilité, régénération),
la reprise des fichiers Excel des départements, la **distribution de
germoplasme** et la **boutique**.

Pile technique : **Django 5 · Django REST Framework · PostgreSQL**.

---

## Démarrer en cinq minutes

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env            # sans DB_NAME, le projet tourne sous SQLite
python manage.py migrate
python manage.py initialiser_demo    # collection pilote riz + comptes d'essai
python manage.py runserver
```

- API : <http://127.0.0.1:8000/api/>
- Administration : <http://127.0.0.1:8000/admin/>

Comptes de démonstration, mot de passe `fofifa2026demo` :

| Identifiant    | Rôle                      |
| -------------- | ------------------------- |
| `hery`         | Administrateur            |
| `curateur.riz` | Gestionnaire de collection |
| `technicien1`  | Technicien                |
| `commercial`   | Responsable commercial    |
| `direction`    | Direction                 |

### Passer sur PostgreSQL

Renseigner `DB_NAME`, `DB_USER`, `DB_PASSWORD` dans `.env`, puis `migrate`.
Sans ces variables, le projet utilise SQLite, pratique pour démarrer mais à ne
pas garder en production : SQLite verrouille la base entière le temps d'une
écriture, ce qui bloque dès que plusieurs personnes saisissent ensemble.

La marche à suivre complète — installation sous Windows, création du rôle,
transfert des données existantes, sauvegarde quotidienne — est dans
[`docs/PostgreSQL.md`](docs/PostgreSQL.md).

---

## Les règles de gestion, et où elles sont écrites

Ce sont elles qui protègent le patrimoine génétique. Chacune est couverte par
un test (`python manage.py test`).

| Règle | Où |
| --- | --- |
| Un numéro d'accession n'est **jamais réutilisé** : la suppression est refusée, une accession perdue passe au statut « historique » | `Accession.delete()` |
| Un lot sous le **seuil de germination** (75 % par défaut, ajustable par taxon) est bloqué à la distribution | `Lot.bloque` |
| Un lot dont la quantité tombe sous 5 individus est également bloqué | `Lot.quantite_critique` |
| Aucune sortie supérieure au stock, ni sur un lot bloqué | `Lot.sortir()` |
| La sortie de matériel est réservée au **curateur** | `LotViewSet.roles_validation` |
| Le **stock de conservation ne se vend jamais** : un produit ne peut être rattaché qu'à un lot d'usage « commercial », quel que soit le chemin d'écriture | `Produit.save()` |
| Le stock commercial ne sert pas la recherche : une demande de germoplasme ne peut pas pointer un lot commercial | `LigneDemande.clean()` |
| Une commande n'est préparée qu'une fois **payée**, et jamais au-delà du stock | `Commande.preparer()` |
| Le prix est **figé à la commande** : un changement de tarif ne réécrit pas une commande passée | `LigneCommande.save()` |
| Une demande de germoplasme est **servie en entier ou pas du tout** : un seul lot bloqué annule toute la validation | `Demande.accepter()` |
| Le **régime d'accord** (SMTA, APA ou interne) se déduit du matériel et de l'usage déclaré | `Demande.accord_requis()` |
| Un refus de demande doit être **motivé** | `Demande.refuser()` |
| Le **lieu de collecte et les coordonnées GPS** ne sortent jamais par l'API publique | `AccessionPubliqueSerializer` |
| Toute création, modification et sortie est **tracée** | `JournalAudit` (non modifiable) |

Les seuils se règlent dans `.env` : `SEUIL_GERMINATION`,
`SEUIL_QUANTITE_CRITIQUE`, `PERIODICITE_TEST_VIABILITE_ANS`.

---

## Principaux points d'entrée de l'API

Authentification par jeton JWT :

```bash
curl -X POST http://127.0.0.1:8000/api/auth/token/ \
  -H "Content-Type: application/json" \
  -d '{"username":"curateur.riz","password":"fofifa2026demo"}'
```

| Méthode | Chemin | Rôle |
| --- | --- | --- |
| GET | `/api/tableau-de-bord/` | chiffres de l'écran d'accueil du back office |
| GET POST | `/api/accessions/` | registre des accessions |
| GET | `/api/accessions/export-mcpd/` | export CSV au format FAO/Bioversity (Genesys) |
| GET | `/api/accessions/{id}/etiquette/?copies=N` | étiquette PDF avec QR code |
| GET POST | `/api/lots/` | stocks ; `?bloques=1`, `?vendables=1` |
| POST | `/api/lots/{id}/sortir/` | sortie de matériel (curateur) |
| POST | `/api/lots/{id}/entrer/` | entrée de matériel |
| GET POST | `/api/tests-viabilite/` | tests de germination |
| GET | `/api/mouvements/` | historique des entrées et sorties (lecture seule) |
| GET POST | `/api/regenerations/` | campagnes de régénération |
| GET POST | `/api/imports/` | dépôt d'un gabarit Excel rempli |
| GET | `/api/imports/gabarit/` | télécharge le gabarit de collecte vierge |
| GET | `/api/catalogue/` | **public, sans compte** : accessions publiées |
| GET POST | `/api/demandes/` | demandes de germoplasme |
| POST | `/api/demandes/{id}/accepter/` | valide et sert le matériel (curateur) |
| POST | `/api/demandes/{id}/refuser/` | refus motivé (curateur) |
| POST | `/api/demandes/{id}/expedier/` | expédition et bordereau |
| GET POST | `/api/produits/` | catalogue de la boutique (commercial) |
| GET POST | `/api/commandes/` | commandes |
| POST | `/api/commandes/{id}/paiement/` | encaissement mobile money ou virement |
| POST | `/api/commandes/{id}/preparer/` | sort le stock commercial |
| GET | `/api/commandes/{id}/facture/` | facture PDF |
| GET POST | `/api/zones-livraison/` | barème de livraison |
| GET | `/api/tableau-de-bord-ventes/` | chiffres de l'écran « Ventes » |
| GET | `/api/boutique/` | **public, sans compte** : produits publiés |
| GET | `/api/boutique/points-de-retrait/` | **public** : stations de retrait |
| POST | `/api/boutique/commander/` | **public** : commande sans compte |
| GET | `/api/boutique/suivi/{numero}/?telephone=…` | **public** : suivi d'une commande |
| GET | `/api/boutique/suivi/{numero}/?telephone=…&pdf=1` | **public** : facture PDF du client |
| GET | `/api/boutique/zones-livraison/` | **public** : barème de livraison |
| GET | `/api/journal/` | journal d'audit |
| GET | `/api/utilisateurs/moi/` | profil de l'utilisateur connecté |

---

## Reprendre les fichiers Excel des départements

Le gabarit envoyé aux départements est livré dans
`docs/Gabarit_Collecte_BanqueGenes_FOFIFA.xlsx` : onglets **Accessions**,
**Stocks** et **Produits à vendre**, libellés en ligne 3, codes MCPD en
ligne 4, exemple en ligne 5, données à partir de la ligne 6.

```bash
# Contrôler un fichier sans rien enregistrer
curl -X POST http://127.0.0.1:8000/api/imports/ \
  -H "Authorization: Bearer $JETON" \
  -F "fichier=@Collecte_BanqueGenes_Riz.xlsx" \
  -F "type_import=ACCESSIONS" -F "simulation=1"
```

La réponse donne les lignes lues, créées, mises à jour et **rejetées avec leur
motif** (`rejets`). Rejouer sans `simulation=1` enregistre pour de bon. Un
second import met à jour les accessions existantes au lieu de les dupliquer.

Importer **les accessions avant les stocks** : un lot dont le numéro
d'accession est inconnu est rejeté, jamais créé au passage.

Si le fichier nomme un site qui n'existe pas encore, l'import le crée et
l'ajoute au périmètre de celui qui importe, pour qu'il voie ce qu'il vient
d'enregistrer. Un site qui existait déjà, hors de son périmètre, ne lui est
pas ouvert pour autant : le rapport le signale afin qu'il demande l'accès.

---

## Structure

```
config/              paramètres, URLs
apps/core/           utilisateurs, rôles, droits, journal d'audit
apps/referentiels/   taxons, sites, emplacements, partenaires, descripteurs
apps/conservation/   accessions, lots, mouvements, viabilité, régénération
apps/imports/        lecture du gabarit Excel
apps/distribution/   demandes de germoplasme, accords SMTA et APA
apps/ventes/         produits, clients, commandes, paiements
frontend/            back office React (Vite)
docs/                gabarit de collecte
```

Le modèle est **multi-domaines** : chaque accession porte un domaine (végétal,
forestier, animal, aquacole) et les champs propres à un domaine passent par le
modèle `Descripteur`, sans migration à chaque nouvelle recherche.

---

## Tests

```bash
python manage.py test          # 114 tests
```

Les tests d'import travaillent sur le **vrai gabarit** de `docs/` : si le
fichier change, ils le signalent.

---

## Interface web

Une seule application React dans `frontend/`, deux espaces : le **site public**
à la racine et le **back office** sous `/admin`. Voir `frontend/README.md`.

```bash
cd frontend && npm install && npm run dev   # http://localhost:5173
```

Vite transmet `/api` à Django : lancez les deux, dans deux terminaux.

## Les trois régimes de sortie

Le matériel d'une banque de gènes ne sort pas tous de la même façon.

| Sortie | Régime | Chemin dans le code |
| --- | --- | --- |
| Germoplasme pour la recherche, cultures du système multilatéral | Traité international, accord type SMTA | `Demande` → `accord_requis()` renvoie `SMTA` |
| Autre matériel, usage commercial ou demandeur étranger | Accès et partage des avantages (APA) | `accord_requis()` renvoie `APA` |
| Transfert entre départements du FOFIFA | Interne | `accord_requis()` renvoie `INTERNE` |
| Semences et produits diffusables | Vente | `Produit` → `Commande` |

Le régime proposé est calculé, pas deviné à la main : le curateur peut le
remplacer, mais il part d'une proposition cohérente avec le matériel demandé.

## Documents et messages

- **Étiquette** : `/api/accessions/{id}/etiquette/` rend un PDF au format
  90 × 55 mm, avec un QR code du numéro d'accession, à coller sur la boîte.
- **Facture** : `/api/commandes/{id}/facture/` rend la facture. Elle porte la
  mention « acquittée » seulement si tout est encaissé.
- **Courriel et SMS** : à la commande et quand elle est prête, ainsi qu'à la
  décision sur une demande de germoplasme. En développement, les courriels
  s'affichent dans le terminal et les SMS dans le journal : **rien n'est
  réellement envoyé et rien n'est à configurer**. En production, renseignez
  `EMAIL_HOST` et, pour les SMS, `PASSERELLE_SMS` avec le chemin d'une classe
  exposant `envoyer(numero, texte)`.

## Les alertes du lundi

`python manage.py envoyer_alertes` envoie à chaque curateur, dans son
périmètre, ce qui demande une action : lots bloqués sans régénération lancée,
régénérations dont la date annoncée est passée, lots dont le test de viabilité
arrive à échéance. Rien à signaler, rien n'est envoyé — une alerte qui arrive
pour rien finit par n'être plus lue.

`--simulation` affiche sans envoyer. `--sms` ajoute un résumé par SMS.

À planifier une fois par semaine : Planificateur de tâches Windows → tous les
lundis à 7 h → `outils\alertes_hebdo.bat`. Le même contenu s'affiche dans
l'application, panneau « Ma semaine » du Pilotage.

---

## Ce qui reste à faire

- **Paiement mobile money réel** : la commande enregistre un paiement « en
  attente » et c'est le responsable commercial qui le confirme. Le modèle
  `Paiement` est prêt à recevoir l'API d'un opérateur ou d'un agrégateur.
- **Relecture du malgache** : les traductions du site public sont une première
  version, à faire relire par un locuteur natif avant mise en ligne.
- Export comptable des ventes
- Mise en ligne : hébergement, HTTPS, copie des sauvegardes hors site
  (PostgreSQL et le script de sauvegarde sont faits, voir `docs/PostgreSQL.md`)

