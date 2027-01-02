<p align="center">
  <img src="logo_github.png" alt="Trombideo" width="180">
</p>

# Trombideo 🎬

**Trombideo** = *trombinoscope* + *vidéo*.

Petit utilitaire Python (Windows) qui génère un PNG « résumé » d'une ou plusieurs vidéos : une grille d'images prises à des instants aléatoires, dont une vignette **2× plus grande** (optionnelle) placée au hasard, le tout surmonté d'un bandeau-titre avec les métadonnées.

![Aperçu Trombideo](docs/exemple.png)

*Image d'exemple générée à partir d'une vidéo libre de droits de [Matthias Groeneveld sur Pixabay](https://pixabay.com/fr/videos/vue-a%C3%A9rienne-vue-plongeante-drone-370702/).*

## ⬇️ Téléchargement

Pas envie d'installer Python ? Téléchargez **Trombideo.exe** directement depuis la [page des releases](https://github.com/dalbertini/Trombideo/releases) : un simple exécutable Windows, aucune installation, le logo du projet à côté suffit.

## 🖥️ L'interface

Fenêtre sombre et épurée : zone de dépôt avec le logo en filigrane tant qu'aucune vidéo n'est chargée, puis options de grille, ratio, filigrane et dossier de sortie.

![Interface Trombideo](docs/interface.png)

## ✨ Fonctionnalités

- **Mode batch** : liste de vidéos, glisser-déposer d'une ou plusieurs vidéos (ou d'un dossier entier) dans la fenêtre, ou sélection multiple via le bouton
- **Gestion de la liste** : boutons « Ajouter », « Retirer » (sélection seulement) et « Vider », chemin complet en info-bulle au survol
- **Réglages mémorisés** : grille, ratio, options et dossier de sortie sauvegardés automatiquement et restaurés au démarrage
- Bouton **« Ouvrir le PNG »** pour visualiser le dernier trombinoscope généré en un clic
- Grille par défaut **4×6** : 20 vignettes + 1 grande vignette (bloc 2×2) placée **aléatoirement**, désactivable (grille uniforme)
- **Ratio de vignette au choix** : 16:9, 4:3 ou 1:1
- Bandeau-titre : nom du fichier, durée, résolution, FPS, taille du fichier
- **Horodatage HH:MM:SS** sous chaque vignette
- Tirage aléatoire sur 90 % de la vidéo (5 % de début/fin exclus), ordre chronologique, **graine aléatoire** optionnelle pour reproduire un tirage
- **Filigrane optionnel** « Généré par Trombideo » sur le PNG
- En cas d'erreur sur une vidéo (codec non supporté), le traitement continue et un récapitulatif liste les échecs
- Interface graphique Tkinter **ou** glisser-déposer de vidéos sur le script/exe
- Version et lien du projet affichés dans la fenêtre

## 🚀 Installation (version Python)

```bash
pip install -r requirements.txt
```

> Nécessite Python 3.8+ sous Windows (Tkinter est inclus dans Python). Le glisser-déposer dans la fenêtre nécessite `tkinterdnd2` ; sans lui, le bouton « Ajouter des vidéos » fonctionne toujours.

## 📖 Utilisation

### Interface graphique

```bash
python trombideo.py
```

Glissez vos vidéos dans la fenêtre (ou « Ajouter des vidéos »), ajustez la grille, le ratio et les options, cliquez sur **Générer le trombinoscope PNG**.

### Glisser-déposer sur le script

Glissez une ou plusieurs vidéos sur `trombideo.py` (ou passez-les en argument) :

```bash
python trombideo.py video1.avi video2.mp4
```

## 🔧 Réglages avancés

Les constantes en tête de `trombideo.py` permettent de changer la taille des vignettes (`CELL_W`), les couleurs (`BG`, `FG`, `ACCENT`), les marges, etc.

## 📜 Licence

MIT — voir [LICENSE](LICENSE).
