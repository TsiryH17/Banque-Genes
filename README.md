# Semences FOFIFA — backend

API et back office de la plateforme de gestion de la service des semences du FOFIFA.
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
| Une sortie exige un **destinataire** : partenaire, service, projet ou référence de pièce | `LotViewSet.sortir()` |
| Modifier la quantité d'un lot est un **ajustement d'inventaire motivé**, inscrit au journal | `Lot.ajuster()`, `LotSerializer.update()` |
| Le **solde après mouvement** est recopié sur la ligne : un écart révèle un stock modifié hors journal | `Mouvement.solde_apres` |
| Un barème dont le taux de multiplication tombe **sous 1** est refusé : multiplier ferait perdre de la semence | `calculer()` |
| Un plan **engagé sur le terrain** ne se recalcule plus ; on en crée un nouveau | `PlanMultiplication.modifiable` |
| Une **récolte sans semis** est refusée : elle fausserait le calendrier et la projection | `EtapeViewSet.recolter()` |
| Un semis ne peut puiser que dans un lot de **la variété du plan** | `EtapeViewSet.semer()` |
| Une étape ne tient pas sur une parcelle **plus petite que sa surface** | `EtapeMultiplication.clean()` |
| L'écart d'un relevé à sa parcelle est **calculé une fois puis figé** : recalculé, il changerait si le contour était corrigé | `ReleveTerrain.save()` |
| Une parcelle **sans coordonnées** ne permet ni de confirmer ni d'accuser : on signale le manque | `Parcelle.contient()` |
| Une parcelle se rattache à une **commune ou un fokontany**, jamais à une région ou un district | `ParcelleSerializer.validate_zone()` |
| Le découpage se **recharge** depuis le BD100, il ne se corrige pas dans l'application | `ZoneViewSet` (lecture seule) |
| Une zone dont le **parent reste introuvable** est laissée orpheline plutôt que raccrochée au hasard | `importer_bd100` |
| Le **code d'un fokontany est composé** avec celui de sa commune : seul, il n'est pas unique | `importer_bd100_fofipatrim` |
| Le découpage **remplacé** laisse les libellés recopiés sur la parcelle, mais plus de contrôle de cohérence | `Parcelle.zone` en `SET_NULL` |
| La perte retenue par étape est le **maximum** des incidents, non leur somme | `EtapeMultiplication.perte_signalee_pourcent` |
| Une **culture de rente** ne se multiplie pas : barème et plan sont refusés, avec renvoi au bon écran | `motif_de_refus()`, `BaremeMultiplication.clean()` |
| Une commande **annulée** n'est pas une vente ; une commande **non payée** n'est pas un encaissement | `rente.suivi()` |
| Une action en POST qui **n'écrit rien** suit les droits de lecture, pas d'écriture | `actions_consultation` |

Les seuils se règlent dans `.env` : `SEUIL_GERMINATION`,
`SEUIL_QUANTITE_CRITIQUE`, `PERIODICITE_TEST_VIABILITE_ANS`,
`DELAI_CONDITIONNEMENT_JOURS`.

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

### Semences et multiplication

| Méthode | Adresse | Ce que ça fait |
|---|---|---|
| `GET/POST` | `/api/demandes-semence/` | demandes de semence, par campagne |
| `POST` | `/api/demandes-semence/<id>/planifier/` | crée le plan qui satisfait la demande |
| `POST` | `/api/plans/apercu/` | simule un plan sans rien enregistrer |
| `POST` | `/api/plans/<id>/calculer/` | refait les étapes d'un plan en brouillon |
| `POST` | `/api/plans/<id>/valider/` | fige le plan |
| `GET` | `/api/plans/<id>/projection/` | où l'on arrive, et le déficit prévisible |
| `POST` | `/api/etapes/<id>/semer/` | enregistre le semis et sort la semence du lot |
| `POST` | `/api/etapes/<id>/recolter/` | enregistre la récolte et crée le lot produit |
| `GET/POST` | `/api/parcelles/` | parcelles, point ou contour |
| `GET` | `/api/parcelles/carte/` | positions et contours pour l'affichage |
| `GET/POST` | `/api/releves/` | relevés de terrain géolocalisés (création seule) |
| `GET/POST` | `/api/incidents/` | cyclone, vol, grêle, manque d'intrants… |
| `GET/POST` | `/api/baremes/` | doses de semis et rendements par variété |
| `GET` | `/api/alertes-semences/` | tout ce qui menace une campagne |
| `GET` | `/api/tableau-semences/` | chiffres de l'accueil de l'espace semences |
| `GET` | `/api/zones/` | découpage administratif, filtrable par niveau et parent |
| `GET` | `/api/zones/carte/` | contours allégés d'un niveau, pour le fond de carte |
| `GET` | `/api/suivi-ventes/` | stock, ventes et transactions par filière |
| `POST` | `/api/produits/<id>/publication/` | met un produit en vente ou l'en retire |
| `GET` | `/api/tracabilite/` | sorties par agent, lignes sans justificatif |
| `GET` | `/api/mouvements/export/` | journal des mouvements en CSV |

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
apps/semences/       demandes, plans de multiplication, parcelles, suivi de terrain
frontend/            back office React (Vite)
docs/                gabarit de collecte
```

Le modèle est **multi-domaines** : chaque accession porte un domaine (végétal,
forestier, animal, aquacole) et les champs propres à un domaine passent par le
modèle `Descripteur`, sans migration à chaque nouvelle recherche.

---

## Tests

```bash
python manage.py test          # 312 tests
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

Le matériel d'une collection de semences ne sort pas tous de la même façon.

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

## Semences : de la demande à la récolte

La chambre froide garde quelques kilos par variété. Un projet, lui, commande
dix tonnes pour une campagne. Entre les deux il y a deux récoltes, des champs,
des producteurs — et des cyclones. C'est l'objet de `apps/semences/`.

### Les trois rangs

```
pré-base (G0)   petites quantités issues de la collection
base (G1)       première récolte, semée à son tour
certifiée (G2)  le produit livré au demandeur
```

Trois rangs, deux cultures : un rang se franchit en semant le précédent.

### Le calcul, à rebours

Le plan ne part pas du stock, il part de la commande. Pour récolter Q kilos il
faut en semer Q divisé par le taux de multiplication ; appliqué deux fois, on
remonte jusqu'à la pré-base.

Le taux n'est pas saisi : il se déduit du barème de la variété
(`BaremeMultiplication`), soit `rendement ÷ dose de semis`, moins les pertes au
conditionnement. Saisir les trois chiffres garantirait qu'un jour les trois se
contredisent.

```
objectif 10 000 kg, taux ×14
  rang 2 : semer   714 kg de base       → récolter 10 000 kg de certifiée
  rang 1 : semer    51 kg de pré-base   → récolter    714 kg de base
```

Le nombre de cultures n'est pas figé à deux : quand la pré-base disponible ne
suffit pas, `cycles_necessaires()` en ajoute une. Un barème dont le taux
tombe sous 1 est refusé — multiplier ferait perdre de la semence.

Le calendrier se calcule de la même façon, en remontant de la date de
livraison : 45 jours de conditionnement avant la livraison
(`DELAI_CONDITIONNEMENT_JOURS`), puis la durée du cycle, puis 21 jours entre
une récolte et le semis suivant.

`POST /api/plans/apercu/` simule sans rien écrire : c'est l'écran qui répond
à « on me demande dix tonnes pour 2028, est-ce jouable ? ».

### La projection, et pourquoi elle vaut le détour

La récolte d'un rang est la semence du suivant. Si le rang 1 ne donne que la
moitié de l'attendu, le rang 2 ne pourra semer que la moitié, et l'objectif
tombe de moitié aussi — même si sa parcelle se porte bien. C'est ce que le
tableur de fin de campagne découvre trop tard.

`projection()` suit cette chaîne et tient compte des incidents ouverts : un
cyclone déclaré avec 45 % de pertes fait apparaître le déficit le jour même,
pas à la livraison. La perte retenue par étape est le **maximum** des
incidents, non leur somme : un cyclone qui détruit la moitié du champ et une
grêle qui en détruit un tiers ne font pas 83 % de pertes, ils frappent en
partie les mêmes pieds.

### Le découpage administratif vient du BD100

Région, district, commune et fokontany ne sont plus du texte libre. Ils
viennent du **BD100**, la base de données au 1/100 000 de la
Foiben-Taosarintanin'i Madagasikara — la même source que FOFIPATRIM, ce qui
permet aux deux applications de parler du même terrain.

Deux chemins d'import, selon ce dont on dispose.

**Depuis FOFIPATRIM**, qui a déjà constitué le jeu complet — c'est la voie
courte, et une seule commande suffit :

```
python manage.py importer_bd100_fofipatrim chemin/vers/bd100.json.gz
```

Le fichier se trouve dans `backend/patrimoine/donnees/`. Il contient les
quatre niveaux — 22 régions, 114 districts, 1 578 communes, 17 455 fokontany —
et sa hiérarchie est complète : pas un seul parent introuvable. L'import
prend environ cinq secondes et occupe une trentaine de mégaoctets.
`--sans-fokontany` s'arrête à la commune quand le niveau le plus fin n'est
pas nécessaire ; `--essai` lit et compte sans rien enregistrer.

Trois points méritent d'être connus. Les contours y sont **stockés projetés**
dans le repère de la carte de FOFIPATRIM ; l'import inverse la projection,
qui est une affinité et se renverse donc exactement — l'étendue obtenue
retombe sur Madagascar au quatre-millième de degré près. En revanche, la
précision perdue en amont ne revient pas : FOFIPATRIM a allégé les contours
pour les afficher, ce qui laisse un flou d'environ **45 m sur un fokontany et
240 m sur une commune**. C'est assez pour repérer une commune saisie de
travers, pas pour arbitrer un bornage. Enfin, le code d'un fokontany n'y vaut
que dans sa commune — « 001 » en désigne 1 576 — d'où un code composé
`commune-fokontany` à l'import.

**Depuis les fichiers du FTM**, une couche à la fois, de la plus large à la
plus fine :

```
python manage.py importer_bd100 regions.shp   --niveau REGION
python manage.py importer_bd100 districts.shp --niveau DISTRICT
python manage.py importer_bd100 communes.shp  --niveau COMMUNE
python manage.py importer_bd100 fokontany.shp --niveau FOKONTANY
```

Shapefile ou GeoJSON, au choix. **Ni GDAL ni GeoDjango** : sur un poste
Windows, les installer transforme une mise en route de dix minutes en
après-midi perdue. La lecture des shapefiles passe par `pyshp`, qui est du
Python pur ; le GeoJSON par la bibliothèque standard.

Les noms de colonnes changent d'une édition à l'autre — `NOM`, `ADM3_FR`,
`NOM_COMMUN`… L'import essaie une liste de noms probables et affiche les
colonnes trouvées ; `--champ-nom`, `--champ-code` et `--champ-parent` forcent
le choix. `--essai` lit et compte sans rien enregistrer.

Le rattachement au niveau supérieur se déduit de la couche. Quand il échoue,
l'import **le signale et laisse la zone sans parent** plutôt que de la
raccrocher au hasard : un fokontany rangé sous la mauvaise commune serait
pire qu'un fokontany orphelin, parce qu'il passerait les contrôles.

**Deux versions du contour sont gardées.** L'original sert aux calculs
d'appartenance et doit rester fidèle au relevé ; une version simplifiée
(Douglas-Peucker, tolérance ≈ 200 m) sert à l'affichage. Au 1/100 000, une
commune compte des milliers de sommets dont une trentaine suffit à l'écran.

Une parcelle se rattache à une commune ou à un fokontany, jamais à une région
ou à un district : un territoire de plusieurs milliers de kilomètres carrés
rendrait tout contrôle de position inopérant, puisque n'importe quelle
coordonnée y tombe. La zone remplit alors les quatre libellés, qui sont
**recopiés et non joints** : un export édité dans deux ans doit porter le nom
de la commune tel qu'il était à la saisie.

Un jeu d'exemple (`docs/exemples/decoupage/`) est livré pour que la carte ait
un fond avant le chargement du vrai BD100. Ce sont des rectangles approchés,
pas des limites officielles : l'un ou l'autre import les écrase. Une fois un
découpage en base, `initialiser_demo` n'y touche plus et rattache ses
parcelles de démonstration **par leurs coordonnées**, pas par des noms
inventés — la démonstration tient ainsi aussi bien sur le jeu d'exemple que
sur le BD100 complet.

Le BD100 porte quelques scories de sa source : quatre fokontany s'y appellent
« Name Unknown ». Elles sont importées telles quelles plutôt que corrigées en
silence, pour que l'application et le FTM disent la même chose.

### Parcelles : cultive-t-on là où c'est déclaré ?

Une parcelle se situe de deux façons, cumulables : un point avec un rayon de
tolérance, ou un contour relevé au tour du champ. Quand le contour existe,
c'est lui qui tranche.

Un `ReleveTerrain` porte la position du **téléphone de l'agent au moment du
passage** — pas une saisie. L'écart à la parcelle est calculé une fois, à
l'enregistrement, puis figé : recalculé plus tard, il changerait si quelqu'un
corrigeait le contour, et le contrôle perdrait sa valeur de preuve. Un relevé
hors parcelle ouvre un incident de lui-même.

Pas de GeoDjango : il exige PostGIS et GEOS, ce qui transforme une
installation de deux commandes en chantier d'après-midi. Les deux seules
questions posées — « à quelle distance ? » et « dedans ou dehors ? » — tiennent
en vingt lignes dans `apps/semences/geo.py` (haversine et lancer de rayon),
justes au mètre près sur quelques kilomètres.

**Deux contrôles distincts, à ne pas confondre.** « Hors parcelle » compare le
terrain à la déclaration : un agent s'est rendu sur place et le GPS l'a situé
loin du champ inscrit au contrat. « Hors zone déclarée » compare deux
déclarations entre elles : les coordonnées saisies ne tombent pas dans la
commune cochée. Le premier peut révéler une culture ailleurs ; le second est
une faute de frappe — mais tant qu'elle est là, toutes les alertes de
localisation qui en dépendent sont fausses.

Le rayon de tolérance par défaut est de 300 m. Un GPS de téléphone se trompe
de 5 à 20 m : descendre sous 50 m produirait de fausses alertes.

### La carte

Elle a d'abord été dessinée en SVG dans un cadre fixe. Ce choix avait un
défaut mesurable : à l'échelle de l'île, un pixel valait 760 m, et une
parcelle de 18 ha — 420 m de côté — occupait un demi-pixel. Le contour relevé
au GPS était en base, dessiné par le code, et invisible. Or c'est à cette
échelle-là que se juge la question de départ.

Elle repose donc sur **Leaflet**, qui apporte le zoom, le déplacement et les
tuiles. La bibliothèque est embarquée dans le paquet : seules les tuiles
demandent le réseau.

**Trois fonds au choix.** *Satellite* (imagerie Esri) montre le sol — un
champ, une forêt, un village — ce qu'aucune limite administrative ne dit ;
c'est le fond le plus utile pour juger si le terrain déclaré est seulement
cultivé. *Plan* (OpenStreetMap) situe par les routes et les villages nommés.
*Aucun* laisse les limites du BD100 seules.

**Sans réseau, la carte garde son sens.** Au troisième échec de tuile, le
fond est retiré et un bandeau le dit : les limites viennent de la base, pas
d'un serveur, et la question posée est administrative avant d'être
géographique — cette parcelle est-elle dans la commune déclarée ? Un
rectangle gris muet serait plus trompeur qu'utile.

**Le zoom cadre sur le champ.** Un clic sur une parcelle descend à l'échelle
du terrain : contour relevé, rayon de tolérance, position de chaque passage,
et le trait qui relie un relevé égaré à la parcelle déclarée.

**Les parcelles trop proches à l'écran se regroupent** en dessous du zoom 9,
avec le nombre dans la pastille — à cinquante parcelles, cinquante étiquettes
se recouvrent et la carte ne dit plus rien. Le regroupement se fait sur la
distance et non sur la commune déclarée : P-001 et P-005 déclarent la même
commune mais sont à 300 km l'une de l'autre, et leur pastille commune tombait
au milieu de l'île, là où il n'y a aucune parcelle.

**Annotations.** Chaque repère porte son étiquette en permanence : le code,
le nom une fois assez près, et en corail ce qui ne va pas (« relevé à
6,0 km », « hors de sa zone déclarée »). Une étiquette de groupe nomme ses
parcelles à vérifier avec leur raison. L'écart d'un relevé égaré s'écrit sur
le trait qui le relie à sa parcelle ; une parcelle qui contredit sa zone est
reliée à cette zone par un pointillé, avec la distance. Les noms des régions
s'affichent entre les zooms 6 et 9. Au ras du champ, l'étiquette passe sur le
bord est du contour pour ne pas le couvrir ; près du bord droit de l'écran,
elle passe à gauche du repère.

**Tracer un terrain.** Bouton « Tracer un terrain » (en-tête de Parcelles ou
barre de la carte). On pose les coins du champ un par un sur l'imagerie
satellite ; chaque coin se déplace ensuite à la souris, Retour arrière retire
le dernier, Entrée ou un double-clic ferme le tracé, Échap abandonne. La
surface se calcule à chaque geste. À plus de 20 m par pixel, un coin est
refusé : à cette échelle un clic ne suit plus une haie — un essai avait donné
387 000 ha pour un champ. Une fois fermé, le tracé ouvre le formulaire de la
nouvelle parcelle avec la surface, la position et la commune déjà remplies
(commune trouvée dans le BD100, `GET /api/zones/contenant/`). La surface reste
modifiable : celle du contrat fait foi. Depuis la fiche d'une parcelle, le
menu « ⋯ » propose de tracer ou retracer son contour ; un écart de plus de 50 %
entre tracé et contrat est signalé.

**Disponibilité.** Une parcelle est *libre* si elle est active et qu'aucun
rang ne l'occupe aujourd'hui ; *réservée* si elle est libre maintenant mais
qu'un rang y est prévu plus tard (la date est affichée) ; *occupée* du semis
à la récolte prévue d'un rang (un rang sans date occupe dès maintenant, par
prudence) ; *indisponible* si elle est en repos, en litige ou abandonnée.
Calcul dans `Parcelle.disponibilite()`, exposé par l'API et la carte, filtre
`?disponibles=1`. La carte a une lecture « Disponibilité » qui colore les
repères et les contours selon ces quatre états ; la liste a la colonne et le
filtre « Disponibles maintenant ». Quand on choisit la parcelle d'un rang de
multiplication, chaque parcelle est jugée pour ce rang — assez grande, et
libre du semis à la récolte prévus — et celles qui conviennent passent en
tête.

**La légende est posée sur la carte**, en haut à droite, et repliable. Elle
résume la vue (« 4 parcelles · 2 à vérifier ») et ne liste que les signes
visibles au zoom courant ; ce qui apparaîtra en zoomant est annoncé en une
ligne. Repliée d'office sur téléphone. Le cadrage tient compte de sa place :
aucune parcelle ne tombe dessous.

**Un curseur de temps** rejoue les relevés dans l'ordre. Une position isolée
dit peu ; c'est le rythme des passages qui trahit la parcelle jamais visitée
ou toujours relevée au même endroit. Il gradue les dates réellement relevées
et non les jours, sinon il resterait immobile pendant les longues périodes
sans visite.

**La zone déclarée est tracée en teinte neutre**, une fois par zone. La
colorer selon la cohérence serait trompeur : deux parcelles partagent souvent
la même commune, et celle de P-001 virerait au rouge à cause de P-005, qui la
déclare aussi. Le verdict appartient à la parcelle — c'est son repère qui le
porte.

**Licence des tuiles.** L'imagerie Esri et OpenStreetMap sont utilisées avec
leur attribution, affichée sur la carte. Comme pour le BD100, il revient au
FOFIFA de vérifier que cet usage institutionnel est couvert par leurs
conditions. Le bouton *Aucun* permet de s'en passer entièrement.

### Alertes

Rien n'est stocké : `apps/semences/alertes.py` lit l'état présent. Une table
d'alertes se remplit de lignes périmées que plus personne ne croit ; les
incidents, eux, sont des faits, et ceux-là sont enregistrés.

Sept familles, les irréversibles d'abord : déficit prévisionnel, culture hors
parcelle, incident grave ouvert, pré-base non réservée, parcelle sans
position, retard de calendrier, culture sans relevé depuis 45 jours.

### Cultures de rente : l'autre filière

Cacao, vanille, café, girofle ne passent pas par l'échelle de multiplication.
Ce sont des cultures pérennes : la récolte entre au magasin telle quelle, et
la question n'est plus « combien semer » mais « qu'est-ce qu'il reste, à quel
rythme ça part, et combien est réellement rentré ».

`Taxon.filiere` tranche entre les deux chemins :

| Filière | Parcours | Écran |
|---|---|---|
| `SEMENCE` | pré-base → base → certifiée | Multiplication |
| `RENTE` | récolte → magasin → vente | Cultures de rente |

Les garde-fous suivent. Un barème de multiplication sur une culture de rente
est refusé à la validation ; le simulateur de plan répond par un motif qui
renvoie au bon écran plutôt que par un formulaire vide. Le taux de
multiplication de la vanille n'existe pas, et proposer de le saisir
inviterait à inventer un chiffre.

**Vendu n'est pas encaissé.** C'est la distinction qui structure l'écran de
suivi (`GET /api/suivi-ventes/?filiere=RENTE`). Une commande en attente de
paiement compte dans le chiffre d'affaires engagé, pas dans l'encaissé ; une
commande annulée ne compte nulle part. Confondre les deux revient à annoncer
un résultat qu'on n'a pas, et c'est exactement ce qu'un tableur fait.

Les totaux et le détail des transactions sont servis dans la même réponse.
Deux appels séparés se seraient désynchronisés dès qu'une commande tombe
entre les deux, et l'écran aurait affiché des totaux que ses propres lignes
contredisent.

La quantité vendue est agrégée en Python et non en SQL : elle dépend du mode
d'achat — au poids ou au conditionnement — ce qui est une règle du modèle
(`LigneCommande.quantite_consommee`) et non une colonne. La dupliquer en SQL,
c'est se préparer deux vérités qui divergeront.

Côté public, la boutique a deux rayons. Les filtres agronomiques — altitude,
durée du cycle, tolérance — disparaissent dans le rayon « cultures de rente » :
un exportateur de vanille ne choisit pas selon l'altitude de son terrain, et
mieux vaut pas de filtre qu'un filtre qui ne peut rien trouver.

---

## Traçabilité des sorties de stock

Le journal des mouvements existait, mais il avait un trou : sortir par
l'action « sortir » laissait une ligne, tandis que **corriger le champ
« quantité » par l'API ou le formulaire n'en laissait aucune**. Une sortie
dissimulée ressemblait alors à une correction d'inventaire.

Trois changements ferment la porte :

1. **Toute modification de quantité passe par `Lot.ajuster()`**, qui exige un
   motif et inscrit un mouvement d'ajustement. Le sérialiseur refuse un PATCH
   sur `quantite` sans `motif_ajustement`.
2. **Une sortie exige un destinataire** : partenaire, service, projet, ou la
   référence d'une pièce. Sans cela, `POST /api/lots/<id>/sortir/` répond 400.
3. **Le solde après mouvement est recopié sur la ligne.** Si le solde d'une
   ligne ne correspond pas à celui de la précédente plus ou moins la quantité,
   le stock a été modifié en dehors du journal — c'est détectable à la lecture.

`GET /api/mouvements/?non_justifies=1` isole les lignes qui ne permettraient
pas, six mois plus tard, de dire où est passée la semence.
`GET /api/tracabilite/` donne le décompte par agent, et
`GET /api/mouvements/export/` sort le journal en CSV pour un contrôle interne.

---

## Deux espaces dans le back office

Le back office couvre deux métiers qui ne se croisent presque jamais : ce qui
alimente le site (accessions publiées, fiches variétés, produits, commandes,
comptes) et le magasin avec les champs (sorties, demandes de semence,
multiplication, parcelles). Un même menu pour les deux obligeait tout le monde
à lire quinze entrées pour en utiliser cinq.

Le menu présente donc **Ressources** (`/admin`) et **Semences**
(`/admin/semences`). Le choix n'est pas gardé en mémoire : il se déduit de
l'adresse, ce qui fait qu'un lien partagé ouvre toujours le bon espace et
qu'un retour en arrière du navigateur ne laisse pas le menu en désaccord avec
la page.

### Règles d'interface

Retour reçu : « on se perd dans le back office ». La refonte applique quatre
règles, à suivre pour tout nouvel écran.

1. **Un écran, une action principale.** Un seul bouton ambre par écran ou
   par carte. Les gestes rares vont dans le menu « ⋯ » (`MenuActions`). Sur un
   plan de multiplication, seul le rang en cours propose un geste ; les
   suivants disent qu'ils attendent la récolte du précédent.
2. **Découper plutôt qu'empiler.** Deux vues qui répondent à deux questions
   vont dans deux onglets (`Onglets`, synchronisés avec l'adresse par
   `useVue` : un lien copié rouvre la même vue). Exemples : Parcelles
   (Liste / Carte), Plan (Suivi / Calcul), Cultures de rente (Produits /
   Transactions).
3. **Les formulaires glissent depuis la droite** (`Tiroir`) au lieu de
   s'ouvrir au milieu de la page et de repousser la liste.
4. **Regrouper ce qui parle du même sujet.** L'écran Campagne montre une
   carte par parcelle ou par plan, et non une ligne par alerte : P-001,
   frappée d'un cyclone, d'un relevé égaré et d'un incident, tient en une
   carte au lieu de trois lignes. Côté serveur, chaque alerte porte un
   `titre`, un `detail` et un `sujet_cle` pour ce regroupement ; le
   `message` complet reste disponible.

Les briques sont dans `frontend/src/composants/Page.jsx` : `EnTetePage`,
`Onglets`, `Puces` (filtres), `MenuActions`, `Tiroir`, `Vide`.

Les icônes viennent de **Phosphor** (`@phosphor-icons/react`), exposées par
`composants/Icones.jsx` sous des noms métier (`Icone.Semer`,
`Icone.Recolter`, `Icone.Parcelle`…). Navigation en deux tons, gestes au
trait plein. Chaque entrée de menu a désormais son icône propre — l'ancien
jeu dessiné à la main donnait le même histogramme à « Multiplication » et à
« Barèmes ».

Sous 1 000 px de large, le menu passe derrière un bouton ☰ : un technicien
sur sa parcelle voit la page, pas le menu.

---

### Lignes cliquables et fenêtre de description

Chaque ligne de liste s'ouvre d'un clic (ou au clavier : Tab puis Entrée) sur une
fenêtre de description à droite. On y lit la fiche complète, on passe à la ligne
voisine avec ← / → (ou les flèches du clavier), et on retrouve les actions utiles
(modifier, planifier, mettre en vente, ouvrir la page complète…). Les boutons, liens
et menus présents dans la ligne gardent leur propre geste. Commandes et demandes de
la recherche ouvrent leur fenêtre de traitement habituelle.

Pour une nouvelle liste : `const apercu = useApercu({ decrire, libelle })`, puis
`<tr {...apercu.ligne(item, i, liste)}>` et `{apercu.panneau}` à la racine du
composant. Les fonctions `decrire…` sont dans `composants/apercus.jsx`.

## Barre de domaines du site public

Le FOFIFA couvre quatre domaines, et un visiteur venu pour du reboisement n'a
rien à faire dans les alevins. Le domaine se choisit une fois, en haut de
page, et tient pour tout le site : accueil, boutique et catalogue. Le titre et
l'accroche de l'accueil suivent le rayon (« une boutique de semences » devient
« de graines » en forestier).

Le choix est gardé dans le navigateur et adopté depuis l'adresse au premier
affichage : un lien `?domaine=FORESTIER` partagé par SMS ouvre le bon rayon.

Au catalogue scientifique, la colonne de vente porte un **indicateur binaire**
— disponible ou non — et le mot « disponible » ne désigne plus que la vente.
La diffusion aux chercheurs se lit « sur demande », ce qui évite de faire
croire qu'une accession conservée est à vendre.

---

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
- **Multiplicateurs sous contrat** : les producteurs sont des `Partenaire` de
  type « producteur ». Un vrai suivi contractuel — surface engagée, prix de
  rachat, pénalités — demanderait un modèle à part.
- **Relief et routes** : la carte trace les limites administratives du BD100,
  pas le terrain. Un fond raster embarqué (MBTiles de la région) ajouterait le
  relief et les pistes sans dépendre d'Internet.
- **Couches du BD100 autres qu'administratives** : hydrographie, routes,
  occupation du sol. L'import ne lit aujourd'hui que les polygones.
- **Polices auto-hébergées** : `frontend/index.html` charge Syne, Hanken
  Grotesk et Martian Mono depuis Google Fonts. Sur une liaison lente ou
  coupée, les titres retombent sur une police système. Copier les fichiers
  dans `frontend/public/polices/` rendrait l'affichage indépendant du réseau.
- Export comptable des ventes
- Mise en ligne : hébergement, HTTPS, copie des sauvegardes hors site
  (PostgreSQL et le script de sauvegarde sont faits, voir `docs/PostgreSQL.md`)

