# Diagrammes UML — banque de gènes FOFIFA

Deux familles de diagrammes, trois vues chacune, toutes relevées sur le code de
l'application. **Quand un modèle Django ou un parcours change, mettez le modèle
du diagramme à jour et régénérez** — un diagramme qui ment est pire que pas de
diagramme.

| Fichier | Contenu |
|---|---|
| `Cas-utilisation-0*.svg` · `Cas-utilisation-BanqueGenes-FOFIFA.pdf` | cas d'utilisation : espace public, conservation, ventes et administration |
| `Diagramme-de-classes-0*.svg` · `Diagramme-de-classes-BanqueGenes-FOFIFA.pdf` | classes : conservation et distribution, ventes, noyau |
| `diagrammes-uml.html` | les six vues dans une page, avec zoom et impression |

## Régénérer

```
python3 construire_classes.py      # les trois vues de classes, contrôle inclus
python3 cas/construire.py          # les trois vues de cas, contrôle inclus
python3 page.py                    # réassemble diagrammes-uml.html
```

Les deux scripts de construction sortent en erreur dès qu'un défaut subsiste :
il n'est pas possible de publier un diagramme avec une ligne qui en croise une
autre sans s'en apercevoir.

Pour les PDF (un SVG par page) :

```
for f in Cas-utilisation-0*.svg; do rsvg-convert -f pdf -o "_${f%.svg}.pdf" "$f"; done
python3 -c "from pypdf import PdfWriter; import glob; w=PdfWriter(); [w.append(f) for f in sorted(glob.glob('_Cas-utilisation-0*.pdf'))]; w.write('Cas-utilisation-BanqueGenes-FOFIFA.pdf')"
rm _Cas-utilisation-0*.pdf
```

## Les sources

- `modele.py` — les 24 classes et les 6 énumérations, telles que relevées dans les modèles Django
- `vues.py` — le découpage en trois vues de classes, les positions, les liens à router à la main
- `rendu.py` — les boîtes à trois compartiments, le contrôle géométrique
- `routeur.py` — le routage orthogonal sans croisement
- `svg.py` — le tracé
- `cas/vues_cas.py` — les acteurs, les cas et les liens des trois vues de cas
- `cas/formes.py` — acteurs, ellipses, contrôle géométrique
- `cas/svg_cas.py` — le tracé
- `page.py` — l'assemblage de la page HTML

## Pourquoi trois vues par famille

Avec 24 classes et une quarantaine d'associations, un seul canevas impose des
croisements : le graphe n'est pas planaire dès que Produit se retrouve enfermé
entre Accession, Lot et LigneDemande. Le même raisonnement vaut pour les cas
d'utilisation : 33 cas et 13 acteurs sur une page se croiseraient forcément.
UML admet qu'un diagramme soit une projection du modèle, et qu'une classe ou un
acteur figure sur plusieurs diagrammes. Les classes rappelées par leur seul
compartiment de nom ont leur contenu détaillé sur une autre vue ; les acteurs
Direction et Passerelle SMS / courriel reviennent sur deux vues.

## Comment l'absence de croisement est garantie

Pour les classes, `routeur.py` pose une grille de 10 px, marque l'intérieur des
classes comme interdit, puis réserve au fur et à mesure les cases prises par
chaque lien : la case d'un lien devient un obstacle pour les suivants. Un A*
cherche le chemin le moins coûteux, avec pénalité de virage.

`rendu.controler()` et `cas/formes.controler()` vérifient ensuite, segment par
segment, qu'aucune paire de liens ne se coupe ni ne se superpose, et qu'aucun
lien ne traverse une classe ou une ellipse. La génération échoue si un seul
défaut subsiste.

Quatre liens du diagramme de classes traversent le canevas d'un coin à l'autre
et sont tracés à la main, sur un anneau extérieur à voies imbriquées : aucun
chemin intérieur ne les ferait passer.

## Conventions — diagramme de classes

- `+` public, `/` attribut dérivé (calculé, non stocké)
- type après deux-points, multiplicité entre crochets
- losange plein : composition, posée du côté du tout — réservée aux cas où la
  partie est réellement détruite avec le tout
- triangle creux : généralisation
- `{abstract}` : classe abstraite

## Conventions — diagramme de cas d'utilisation

- le rectangle est la frontière du système : les cas sont dedans, les acteurs
  toujours dehors
- trait plein sans pointe : association, l'acteur participe au cas
- flèche pointillée `« include »` : le cas appelle toujours l'autre — par
  exemple « Créer une accession » imprime toujours une étiquette
- flèche pointillée `« extend »` : le cas en prolonge un autre sous condition,
  et la flèche va **vers le cas étendu** — « Bloquer le lot sous le seuil »
  prolonge « Saisir un test de viabilité » seulement si le taux passe sous le
  seuil
- triangle creux entre deux acteurs : généralisation, l'acteur spécialisé
  hérite des cas de l'autre — le Gestionnaire de collection fait tout ce que
  fait le Technicien
- acteurs non humains (Passerelle SMS / courriel, Imprimante, Tâche planifiée) :
  mêmes bonshommes, nommés par leur rôle vis-à-vis du système
