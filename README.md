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
| GET | `/api/catalogue/{numero}/` | **public** : fiche d'une accession, avec les articles en vente |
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
| GET | `/api/boutique/numeros-paiement/` | **public** : comptes mobile money du FOFIFA |
| POST | `/api/boutique/declarer-paiement/` | **public** : le client déclare son transfert (référence ou capture) |
| GET | `/api/paiements/?a_verifier=1` | file des paiements déclarés, à vérifier |
| POST | `/api/paiements/{id}/valider/` | confirme l'encaissement, passe la commande en « Payée » |
| POST | `/api/paiements/{id}/refuser/` | refus motivé ; `annuler_commande: false` rend la main au client |
| GET POST | `/api/numeros-paiement/` | numéros de réception (administrateur) |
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

## Les comptes

Le tout premier compte se crée en ligne de commande, parce qu'il n'y a encore
personne pour l'ouvrir :

```
python manage.py createsuperuser
```

Donnez-lui ensuite le rôle `ADMIN` (écran Comptes ou administration Django).
**Tous les autres comptes s'ouvrent depuis l'application**, écran **Comptes**,
réservé à l'administrateur.

L'administrateur ne choisit pas le mot de passe de ses collègues : l'écran
affiche un mot de passe provisoire, montré une seule fois, que la personne
remplace à sa première connexion. Tant qu'il n'est pas remplacé, l'application
n'ouvre que l'écran de changement.

### Les agents peuvent demander un accès eux-mêmes

Sur l'écran de connexion, « Je travaille au FOFIFA et je n'ai pas encore
d'accès ». L'agent remplit son nom, sa fonction, son courriel, et **choisit
son mot de passe**.

Ce formulaire n'ouvre rien. Il dépose une demande : le compte existe, fermé,
sans rôle décidé, et la connexion est refusée. Les administrateurs reçoivent
un courriel ; la demande apparaît en haut de l'écran Comptes.

L'administrateur l'examine, **choisit le rôle et le périmètre** — jamais repris
de la demande — puis ouvre l'accès ou refuse avec un motif. Une validation
n'a donc rien à transmettre : l'agent se connecte avec le mot de passe qu'il
avait choisi.

Un refus efface la demande, puisqu'elle n'a jamais servi ; le motif reste au
journal.

Deux garde-fous dans `.env` : `LIMITE_DEMANDES_ACCES` (20 par heure et par
adresse IP par défaut — un bureau entier partage souvent une seule adresse) et
`DOMAINES_COURRIEL_AUTORISES`, à renseigner dès que le FOFIFA a son domaine.

Un compte ne se supprime pas, il se ferme : son nom doit rester lisible dans le
journal et sur les gestes qu'il a enregistrés. Le dernier administrateur actif
ne peut ni se dégrader ni se désactiver.

**Le site public ne demande aucun compte** : un client commande avec son nom et
son téléphone, et suit sa commande avec le numéro reçu. C'est voulu — un
compte de plus serait un obstacle de plus entre un agriculteur et ses semences.

---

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

## La boutique : décider, puis payer

Trois choses distinguent cette boutique d'un catalogue ordinaire.

**Le catalogue scientifique mène à la commande.** Chaque ligne du catalogue
ouvre la fiche de l'accession : passeport, agronomie, conduite de culture, et
les articles publiés qui en sont issus. Le bouton « Commander » mène à la page
de la variété. Ce que la page promet, l'API le tient : ni lieu de collecte, ni
coordonnées GPS, ni lot, ni quantités, fiche détaillée comprise — un test le
vérifie champ par champ. Une accession diffusée mais non vendue affiche la
voie du transfert sous accord (SMTA ou APA) plutôt qu'un bouton mort.

**Les données qui font décider sont sur la carte**, pas dans une fiche qu'il
faut penser à ouvrir : cycle, altitude d'adaptation, et surtout le taux de
germination du dernier test de viabilité du lot vendu. Ce taux vient du module
de conservation ; aucun vendeur du marché informel ne peut l'afficher.

**La quantité se saisit de trois façons** : par la surface à semer (le site
calcule avec `Accession.dose_par_hectare`), par le nombre de conditionnements,
ou au poids exact quand `Produit.vente_au_poids` est coché. Une ligne au poids
porte des grammes et un prix au kilo ; elle prélève sur le lot le poids réel,
et non un nombre d'unités. Le prix du vrac se saisit à part (`prix_par_kg`),
car peser et ensacher coûte : à défaut, le prix du conditionnement est ramené
au kilo.

**Le paiement passe par une déclaration vérifiée.** Le client règle sur un des
numéros de la table `NumeroPaiement` — modifiable par l'administrateur, car un
numéro change plus souvent qu'une version du logiciel — puis déclare son
transfert avec la référence ou une capture d'écran. Rien n'avance tant qu'un
agent n'a pas vérifié : ni le statut de la commande, ni le stock. L'agent
valide, demande une correction, ou annule ; les trois décisions sont inscrites
au journal d'audit avec son nom et le motif.

La déclaration est publique mais pas ouverte : elle exige le numéro de commande
**et** le téléphone qui l'a passée, sans quoi n'importe qui pourrait déclarer
sur la commande d'un autre. Elle est limitée en débit, et la capture est
plafonnée à 5 Mo.

## Thème clair du site public

Un bouton dans l'en-tête bascule entre sombre et clair. Le choix est gardé dans
le navigateur ; à la première visite, le site suit la préférence du système.

Le clair n'est pas une inversion des couleurs : **l'ambre et la menthe de la
charte sont illisibles en texte sur fond clair** — `#ffa73c` donne 1,9:1 sur
blanc, `#5eeaa8` à peine 1,5:1, là où AA exige 4,5. Les deux teintes sont donc
assombries dans `.site[data-theme="clair"]`, ce qui règle d'un coup le texte et
les aplats : un bouton ambre foncé porte une encre claire, exactement
l'inverse du mode sombre. Mesures relevées en navigateur : ambre 5,1:1,
menthe 5,0:1, mentions discrètes 4,9:1, bordure des contrôles 3,4:1.

## Fichiers : envoi et téléchargement

Tout ce qui envoie ou télécharge un fichier passe par `api.modifierFichier`,
`api.envoyerFichier` ou `api.telecharger`, jamais par un `fetch` direct. La
raison tient en une ligne : le jeton d'accès dure cinq minutes, et seul le
client API sait le renouveler puis rejouer la requête. Un appel direct à
`fetch` avec l'en-tête `Authorization` fonctionne pendant les cinq premières
minutes d'une session, puis échoue en 401 — c'est-à-dire presque toujours, en
usage réel. Les deux seuls `fetch` directs qui restent visent des points
d'entrée publics, sans jeton.

Voir un 401 dans la console suivi d'un appel à `/auth/token/refresh/` et d'un
second essai réussi est le comportement normal. Un 401 qui reste seul est un
défaut. `DUREE_JETON_ACCES_S` permet de raccourcir le jeton pour tester ce
cycle sans attendre.

Les images d'accession et de produit se posent depuis le back office (bloc
« Photo » de la fiche accession, fenêtre de modification d'un produit) et
ressortent dans le catalogue public et la boutique.

**Une variété, une photo.** La boutique affiche la photo du produit ; à défaut,
celle de son accession. Un sac de 5 kg et un sac de 10 kg sont deux produits
mais la même plante : la photo du curateur suffit aux deux, et le champ
`photo_origine` dit laquelle est affichée. Une photo posée sur le produit prime
toujours, pour les cas où le conditionnement lui-même mérite d'être montré.

**En production, Django ne sert pas `media/`.** La ligne qui l'expose dans
`config/urls.py` est conditionnée à `DEBUG`. Derrière nginx ou Apache, c'est au
serveur web de servir `MEDIA_URL` depuis `MEDIA_ROOT` ; sans cette règle, toutes
les images renverront 404 alors que la base, elle, sera correcte.

Un fichier absent de `media/` — restauration sans les médias, suppression à la
main — ne casse plus l'affichage : la carte retombe sur son cadre de repli.

## Ce qui reste à faire

- **Encaissement automatique** : le client déclare, un agent vérifie à la main.
  Le modèle `Paiement` est prêt à recevoir l'API d'un opérateur ou d'un
  agrégateur, qui remplacerait la vérification manuelle par un rapprochement
  automatique de la référence.
- **Redimensionnement des images à l'envoi** : rien ne limite aujourd'hui le
  poids d'une photo. Un cliché de téléphone fait 4 à 8 Mo, et une page de
  boutique en deviendrait inutilisable en 3G.
- **Sauvegarde du dossier `media/`** : une sauvegarde PostgreSQL ne contient
  que les chemins des fichiers, pas les fichiers. Restaurer la base sans les
  images laisserait toutes les photos cassées.
- **Photos des variétés** : les cadres sont au format 4:3, prêts pour les
  images. Ce sont des photos du FOFIFA qu'il faut — grain, plant au tallage,
  parcelle d'essai — et non des images prises ailleurs, sur un site dont tout
  l'argument est la traçabilité.
- **Classement par rendement** : `Accession.rendement` est un texte libre
  (« 3 à 4 t/ha »), donc ni filtrable ni triable. Un champ numérique permettrait
  le critère « le meilleur rendement », aujourd'hui absent du guide faute de
  données exploitables.
- **Relecture du malgache** : les traductions du site public sont une première
  version, à faire relire par un locuteur natif avant mise en ligne.
- Export comptable des ventes
- Mise en ligne : hébergement, HTTPS, copie des sauvegardes hors site
  (PostgreSQL et le script de sauvegarde sont faits, voir `docs/PostgreSQL.md`)

