# Interface web — site public et back office

Une seule application **Vite + React**, deux espaces :

| Adresse | Espace | Accès |
| --- | --- | --- |
| `/` | Site public et boutique | ouvert à tous |
| `/admin` | Back office | connexion obligatoire |

La charte tient dans deux fichiers : `src/styles/theme.css` pour le back office
(fond sombre) et `src/public/public.css` pour le site (fond clair). Les deux
partagent le coin cassé, les trois polices et le code couleur.

## Lancer

Le backend Django doit tourner sur le port 8000.

```bash
npm install
npm run dev        # http://localhost:5173
```

Vite transmet `/api` à Django, donc aucun réglage de CORS en développement.

Pour la production : `npm run build` produit `dist/`, à servir par Nginx. Le
serveur doit renvoyer `index.html` pour toute adresse inconnue, puisque la
navigation se fait côté navigateur.

## Le site public

| Page | Chemin | Contenu |
| --- | --- | --- |
| Accueil | `/` | vitrine, domaines de recherche, produits de la campagne |
| Boutique | `/boutique` | catalogue des produits, recherche et filtre par domaine |
| Catalogue scientifique | `/catalogue` | accessions publiées, sans donnée de collecte |
| Panier | `/panier` | panier, coordonnées, retrait, paiement |
| Confirmation | `/commande-confirmee` | numéro de commande et suite des opérations |
| Suivi | `/suivi` | état d'une commande, facture PDF, par numéro et téléphone |

Le site est **bilingue français et malgache** : le dictionnaire tient dans
`src/public/langue.jsx`. Les traductions malgaches sont une première version,
à faire relire avant mise en ligne.

Le panier vit dans le navigateur du visiteur : pas de compte, pas de session
serveur. La commande est enregistrée avec un paiement **en attente** : il n'y a
pas de passerelle mobile money réelle, c'est le responsable commercial qui
confirme l'encaissement dans le back office.

## Le back office

| Écran | Chemin | Contenu |
| --- | --- | --- |
| Pilotage | `/admin` | chiffres, alertes de viabilité, collections |
| Accessions | `/admin/accessions` | recherche, filtre, fiche détaillée |
| Créer / modifier | `/admin/accessions/nouvelle` | formulaire passeport complet |
| Stocks | `/admin/stocks` | tous les lots, filtre par usage |
| Viabilité | `/admin/viabilite` | lots sous le seuil |
| Régénération | `/admin/regenerations` | campagnes, et lots à planifier |
| Demandes | `/admin/demandes` | validation, refus motivé, expédition |
| Import Excel | `/admin/imports` | dépôt du gabarit, simulation, lignes rejetées |
| Produits | `/admin/produits` | catalogue de la boutique |
| Commandes | `/admin/commandes` | encaissement, préparation, retrait, facture PDF |
| Référentiels | `/admin/referentiels` | taxons, sites, emplacements, partenaires, descripteurs |
| Journal | `/admin/journal` | registre d'audit, en lecture seule |

## Les droits sont vérifiés deux fois

L'interface cache ce que l'API refuserait : un technicien ne voit pas le bouton
« Accepter » d'une demande, un curateur ne voit pas le formulaire de produit.
Mais **c'est Django qui décide** — l'interface ne fait que lui éviter un refus
inutile. Un appel direct à l'API avec le mauvais rôle reçoit bien un 403.

Même logique pour le formulaire de produit : il ne propose que les lots d'usage
« commercial », parce que l'API refuserait les autres.

## Organisation

```
src/api/client.js            appels HTTP, jetons, renouvellement, messages d'erreur
src/api/Authentification.jsx session, profil, droits par rôle
src/composants/              navigation du back office, icônes, hook de chargement
src/pages/                   écrans du back office
src/public/                  site public, boutique et panier
src/styles/theme.css         charte du back office
src/public/public.css        charte du site public
```
