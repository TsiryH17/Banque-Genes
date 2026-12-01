# Les six ajouts, et ce qu'ils supposent

## 1. Alertes du lundi

Une commande, `envoyer_alertes`, et un panneau « Ma semaine » sur le Pilotage.
Les deux lisent la même fonction : l'écran et le courriel ne peuvent pas se
contredire.

Trois listes, dans le périmètre de chacun : lots bloqués sans régénération
lancée, régénérations en retard, lots à tester. Un lot bloqué pour lequel une
régénération est déjà planifiée ne remonte plus — le curateur a agi, le lui
redire chaque semaine use l'alerte.

Le courriel part par le serveur configuré dans `.env`. En développement, il
s'affiche dans le terminal.

## 2. Scanner d'étiquettes

`/admin/scanner`. Le QR des étiquettes porte le numéro d'accession ; l'écran
accepte aussi un code de lot, et la saisie au clavier quand la caméra ne donne
rien.

Deux lecteurs : celui du navigateur quand il existe (Chrome Android), sinon
jsQR, qui fonctionne partout, iPhone compris. jsQR n'est téléchargé que si on
ouvre l'écran.

**Ce qu'il faut savoir** : un navigateur n'ouvre la caméra qu'en HTTPS, ou en
localhost. Sur un téléphone, le scan ne marchera donc qu'une fois le site
publié avec un certificat. La saisie manuelle, elle, marche partout.

Le périmètre s'applique : scanner n'ouvre pas une porte que les écrans
tiennent fermée.

## 3. Travail en connexion faible

Trois pièces :

- un agent de service (`frontend/public/sw.js`) qui garde la coquille de
  l'application et les dernières lectures de l'API, pour qu'elle s'ouvre sans
  réseau ;
- une file d'attente locale pour les saisies de terrain — test de germination,
  observation de caractérisation — renvoyées automatiquement au retour du
  réseau ;
- un bandeau qui dit l'état : hors connexion, saisies en attente, et ce qui a
  été refusé par le serveur.

**La règle tenue de bout en bout** : on ne fait jamais croire qu'une saisie est
enregistrée alors qu'elle attend. Une saisie refusée au renvoi (stock devenu
insuffisant, doublon) n'est pas supprimée en silence : elle reste affichée avec
son motif, et quelqu'un décide.

L'agent de service ne tourne que sur le site compilé (`npm run build`), pas en
développement.

Un fichier `manifest.webmanifest` permet d'installer l'application sur un
téléphone, utile pour le scan. Il faudra de vraies icônes PNG avant la mise en
ligne : pour l'instant il n'y a que le SVG.

## 4. Fiches variétés

Six rubriques sur l'accession — cycle, rendement, zones adaptées, points forts,
tolérances, conseils de culture. Elles décrivent la variété, pas le
conditionnement : deux sachets de tailles différentes partagent la même fiche.

Une rubrique vide ne s'affiche pas. Une fiche à moitié remplie vaut mieux
qu'une fiche pleine de tirets.

**Ce n'est pas du travail d'informaticien.** Les champs sont là ; le contenu
doit venir des chercheurs. Tant qu'ils sont vides, la boutique se comporte
exactement comme avant.

## 5. Partage WhatsApp et Facebook

Le site public est une application React : les robots de Facebook et de
WhatsApp ne l'exécutent pas et ne verraient qu'une page vide. D'où une page
servie par Django, `/partage/produit/<id>/`, qui porte les balises Open Graph
et renvoie aussitôt le visiteur vers la boutique.

C'est le seul moyen honnête d'avoir un aperçu correct sans réécrire le site en
rendu serveur.

L'aperçu ne montrera une image que si le produit a une photo, et seulement
quand le site sera accessible depuis Internet : Facebook doit pouvoir aller
chercher la page.

## 6. Statistiques annuelles

`/admin/statistiques`, avec sélection de l'année et export CSV. Conservation,
distribution, ventes. Le curateur voit son périmètre, la direction voit tout.

Le CSV porte un marqueur d'encodage pour qu'Excel sous Windows affiche
correctement les accents.
