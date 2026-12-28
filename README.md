# Trombideo 🎬

**Trombideo** = *trombinoscope* + *vidéo*. 

Petit utilitaire Python (Windows) qui génère un PNG « résumé » d'une vidéo : une grille d'images prises à des instants aléatoires, dont une vignette **2x plus grande** placée au hasard, le tout surmonté d'un bandeau-titre avec les métadonnées.

![Aperçu Trombideo](docs/exemple.png)

## ✨ Fonctionnalités

- Grille par défaut **4×6** : 20 vignettes + 1 grande vignette (bloc 2×2) placée **aléatoirement**
- Bandeau-titre : nom du fichier, durée, résolution, FPS, taille du fichier
- **Horodatage HH:MM:SS** sous chaque vignette
- Tirage aléatoire sur 90 % de la vidéo (5 % de début/fin exclus : écrans noirs, génériques), images triées dans l'ordre chronologique
- Grille ajustable (lignes/colonnes) et **graine aléatoire** optionnelle pour reproduire un même tirage
- Interface graphique Tkinter **ou** mode glisser-déposer
- Sortie : `<vidéo>_resume.png` à côté de la vidéo

## 🚀 Installation

```bash
pip install -r requirements.txt
```

(Pilgrim note : nécessite Python 3.8+, Tkinter inclus dans Python sous Windows)

## 📖 Utilisation

### Interface graphique

```bash
python trombideo.py
```

Choisissez la vidéo, ajustez la grille si besoin, cliquez sur **Générer le trombinoscope PNG**.

### Glisser-déposer

Glissez une vidéo sur `trombideo.py` (ou passez-la en argument) :

```bash
python trombideo.py mavideo.avi
```

## 🔧 Réglages avancés

Les constantes en tête de `trombideo.py` permettent de changer la taille des vignettes (`CELL_W`, `CELL_H`), les couleurs (`BG`, `FG`, `ACCENT`), les marges, etc.

## 📜 Licence

MIT — voir [LICENSE](LICENSE).
