#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Trombideo — le trombinoscope d'une vidéo
=============================================================
Génère un PNG « résumé » d'une vidéo : N images prises à des instants
aléatoires, disposées en grille, dont une vignette 2x plus grande (2x2)
placée au hasard, avec un bandeau-titre (nom, durée, résolution, taille)
et un timestamp sous chaque image.

Dépendances : pip install pillow opencv-python
Usage       : python trombideo.py  (ou glisser-déposer une vidéo)
"""

import os
import random
import sys

import cv2
from PIL import Image, ImageDraw, ImageFont

# ----------------------------------------------------------------------
# Constantes / réglages par défaut
# ----------------------------------------------------------------------
COLS = 6          # colonnes
ROWS = 4          # lignes  (4x6 = 24 cellules = 20 petites + 1 grande 2x2)
CELL_W = 320      # largeur d'une petite vignette (px)
CELL_H = 200      # hauteur d'une petite vignette
MARGIN = 14       # marge autour de la planche
GAP = 10          # espace entre vignettes
BANNER_H = 92     # hauteur du bandeau-titre
TS_H = 26         # hauteur de la bande timestamp sous chaque vignette
BG = (18, 18, 22)
FG = (235, 235, 240)
ACCENT = (90, 160, 255)
FONT_SIZE_TITLE = 30
FONT_SIZE_META = 17
FONT_SIZE_TS = 15


# ----------------------------------------------------------------------
# Police : essayer plusieurs polices Windows puis fallback
# ----------------------------------------------------------------------
def get_font(size, bold=False):
    candidates = [
        "C:/Windows/Fonts/seguisb.ttf" if bold else "C:/Windows/Fonts/segoeui.ttf",
        "C:/Windows/Fonts/arialbd.ttf" if bold else "C:/Windows/Fonts/arial.ttf",
        "C:/Windows/Fonts/calibrib.ttf" if bold else "C:/Windows/Fonts/calibri.ttf",
    ]
    for p in candidates:
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                pass
    return ImageFont.load_default()


# ----------------------------------------------------------------------
# Métadonnées (durée, résolution, fps) via OpenCV
# ----------------------------------------------------------------------
def human_size(nbytes):
    for unit in ("o", "Ko", "Mo", "Go"):
        if nbytes < 1024 or unit == "Go":
            return f"{nbytes:.1f} {unit}" if unit != "o" else f"{nbytes} o"
        nbytes /= 1024


def human_duration(sec):
    sec = int(round(sec))
    h, rem = divmod(sec, 3600)
    m, s = divmod(rem, 60)
    return f"{h:d}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"


def read_metadata(path):
    cap = cv2.VideoCapture(path)
    if not cap.isOpened():
        raise RuntimeError("Impossible d'ouvrir la vidéo (codec non supporté ?)")
    frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
    w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    cap.release()
    duration = frames / fps if frames > 0 else 0.0
    return {"duration": duration, "fps": fps, "w": w, "h": h,
            "size": os.path.getsize(path)}


# ----------------------------------------------------------------------
# Extraction d'une image à un instant donné
# ----------------------------------------------------------------------
def grab_frame(path, t_sec, size):
    cap = cv2.VideoCapture(path)
    cap.set(cv2.CAP_PROP_POS_MSEC, t_sec * 1000.0)
    ok, frame = cap.read()
    cap.release()
    if not ok or frame is None:
        return None
    frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    img = Image.fromarray(frame)
    # cover-crop vers le ratio demandé
    tw, th = size
    ratio_t, ratio_i = tw / th, img.width / img.height
    if ratio_i > ratio_t:
        nw = int(img.height * ratio_t)
        x0 = (img.width - nw) // 2
        img = img.crop((x0, 0, x0 + nw, img.height))
    else:
        nh = int(img.width / ratio_t)
        y0 = (img.height - nh) // 2
        img = img.crop((0, y0, img.width, y0 + nh))
    return img.resize(size, Image.LANCZOS)


# ----------------------------------------------------------------------
# Choix des cellules : 1 bloc 2x2 aléatoire + petites cellules restantes
# ----------------------------------------------------------------------
def build_slots(rows, cols):
    """Renvoie (big_slot, small_slots) en coordonnées (row, col)."""
    brow = random.randrange(rows - 1)
    bcol = random.randrange(cols - 1)
    big = (brow, bcol)
    occupied = {(brow + dr, bcol + dc) for dr in (0, 1) for dc in (0, 1)}
    smalls = [(r, c) for r in range(rows) for c in range(cols)
              if (r, c) not in occupied]
    return big, smalls


# ----------------------------------------------------------------------
# Assemblage de la planche
# ----------------------------------------------------------------------
def compose_sheet(video_path, out_path, rows=ROWS, cols=COLS,
                  cell_w=CELL_W, cell_h=CELL_H, seed=None, progress=None):
    if seed is not None:
        random.seed(seed)
    meta = read_metadata(video_path)
    big, smalls = build_slots(rows, cols)
    n_total = len(smalls) + 1          # petites vignettes + la grande
    cell_wh = (cell_w, cell_h)
    big_wh = (cell_w * 2 + GAP, cell_h * 2 + GAP)

    width = MARGIN + cols * cell_w + (cols - 1) * GAP + MARGIN
    height = BANNER_H + rows * (cell_h + TS_H) + (rows - 1) * GAP + MARGIN

    sheet = Image.new("RGB", (width, height), BG)
    draw = ImageDraw.Draw(sheet)
    f_title = get_font(FONT_SIZE_TITLE, bold=True)
    f_meta = get_font(FONT_SIZE_META)
    f_ts = get_font(FONT_SIZE_TS)

    # --- Bandeau-titre -------------------------------------------------
    name = os.path.basename(video_path)
    title = (name if len(name) <= 70 else name[:67] + "...")
    draw.text((MARGIN, 16), title, font=f_title, fill=FG)
    meta_txt = (f"{human_duration(meta['duration'])}   ·   "
                f"{meta['w']}x{meta['h']} px   ·   "
                f"{meta['fps']:.0f} ips   ·   {human_size(meta['size'])}   ·   "
                f"{n_total} vues")
    draw.text((MARGIN, BANNER_H - 30), meta_txt, font=f_meta, fill=(170, 170, 180))
    draw.line([(MARGIN, BANNER_H - 8), (width - MARGIN, BANNER_H - 8)],
              fill=ACCENT, width=3)

    # --- Instants aléatoires --------------------------------------------
    # on évite les 5% de début/fin (noirs, génériques)
    t_min = meta["duration"] * 0.05
    t_max = meta["duration"] * 0.95
    times = sorted(random.uniform(t_min, max(t_min + 0.1, t_max))
                   for _ in range(n_total))

    def stamp(t):
        t = int(round(t))
        h, rem = divmod(t, 3600)
        m, s = divmod(rem, 60)
        return f"{h:02d}:{m:02d}:{s:02d}"

    def place(img, r, c, size_wh, t):
        x = MARGIN + c * (cell_w + GAP)
        y = BANNER_H + r * (cell_h + TS_H + GAP)
        sheet.paste(img, (x, y))
        tw = draw.textlength(stamp(t), font=f_ts)
        draw.text((x + (size_wh[0] - tw) / 2, y + size_wh[1]),
                  stamp(t), font=f_ts, fill=(160, 160, 170))

    # grande vignette : reçoit un instant aléatoire, cellule 2x2
    i_big = random.randrange(n_total)
    t_big = times[i_big]
    if progress:
        progress("Extraction de la grande vignette...")
    img = grab_frame(video_path, t_big, big_wh)
    if img:
        place(img, big[0], big[1], big_wh, t_big)

    k = 0
    for idx, (r, c) in enumerate(smalls):
        while k == i_big:
            k += 1
        if k >= n_total:
            break
        t = times[k]
        if progress:
            progress(f"Extraction image {idx + 1}/{len(smalls)}...")
        img = grab_frame(video_path, t, cell_wh)
        if img:
            place(img, r, c, cell_wh, t)
        k += 1

    sheet.save(out_path, "PNG")
    return out_path, meta


# ----------------------------------------------------------------------
# Interface graphique Tkinter
# ----------------------------------------------------------------------
def main():
    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk

    root = tk.Tk()
    root.title("Trombideo — le trombinoscope de votre vidéo")
    root.geometry("560x430")
    root.configure(bg="#1c1c22")

    style = {"bg": "#1c1c22", "fg": "#ebebf0"}      # labels
    fstyle = {"bg": "#1c1c22"}                        # frames (pas de "fg")
    tk.Label(root, text="Vidéo source :", **style).pack(anchor="w", padx=16,
                                                        pady=(16, 4))
    path_var = tk.StringVar()
    entry = tk.Entry(root, textvariable=path_var, width=62)
    entry.pack(padx=16, fill="x")

    frm = tk.Frame(root, **fstyle)
    frm.pack(padx=16, pady=10, fill="x")
    tk.Button(frm, text="Parcourir...",
              command=lambda: path_var.set(
                  filedialog.askopenfilename(filetypes=[
                      ("Vidéos", "*.avi *.mp4 *.mkv *.mov *.wmv *.webm"),
                      ("Tous les fichiers", "*.*")]))).pack(side="left")

    grid_frame = tk.Frame(root, **fstyle)
    grid_frame.pack(padx=16, pady=6, fill="x")
    tk.Label(grid_frame, text="Colonnes :", **style).grid(row=0, column=0)
    cols_var = tk.IntVar(value=COLS)
    ttk.Combobox(grid_frame, textvariable=cols_var, width=4,
                 values=[3, 4, 5, 6, 7, 8]).grid(row=0, column=1, padx=4)
    tk.Label(grid_frame, text="Lignes :", **style).grid(row=0, column=2)
    rows_var = tk.IntVar(value=ROWS)
    ttk.Combobox(grid_frame, textvariable=rows_var, width=4,
                 values=[2, 3, 4, 5, 6]).grid(row=0, column=3, padx=4)
    tk.Label(grid_frame, text="(grille 4x6 = 20 petites + 1 grande 2x2)",
             bg="#1c1c22", fg="#8a8a95").grid(row=0, column=4, padx=10)

    seed_frame = tk.Frame(root, **fstyle)
    seed_frame.pack(padx=16, pady=6, fill="x")
    tk.Label(seed_frame, text="Graine aléatoire (optionnel, "
             "vide = nouveau tirage à chaque fois) :", **style).pack(side="left")
    seed_var = tk.StringVar()
    tk.Entry(seed_frame, textvariable=seed_var, width=10).pack(side="left",
                                                               padx=8)

    status = tk.Label(root, text="", **style)
    status.pack(fill="x", padx=16)
    bar = ttk.Progressbar(root, mode="determinate")
    bar.pack(fill="x", padx=16, pady=4)

    def run():
        video = path_var.get().strip()
        if not video or not os.path.exists(video):
            messagebox.showerror("Erreur", "Choisis d'abord une vidéo valide.")
            return
        seed = seed_var.get().strip()
        seed = int(seed) if seed.isdigit() else None
        base, _ = os.path.splitext(video)
        out = base + "_resume.png"
        # nombre total d'extractions : petites vignettes + la grande
        bar.config(maximum=(rows_var.get() * cols_var.get() - 3))
        bar.config(value=0)
        try:
            def progress(msg):
                status.config(text=msg)
                bar.step(1)
                root.update_idletasks()

            compose_sheet(video, out, rows=rows_var.get(),
                          cols=cols_var.get(), seed=seed, progress=progress)
            status.config(text="Terminé ✓")
            if messagebox.askyesno("Terminé", f"PNG créé :\n{out}\n\nL'ouvrir ?"):
                os.startfile(out)  # Windows
        except Exception as e:
            messagebox.showerror("Erreur", str(e))
            status.config(text="Échec")

    tk.Button(root, text="Générer le trombinoscope PNG", command=run,
              bg="#2b6cb0", fg="white", padx=10, pady=6).pack(pady=12)
    root.mainloop()


if __name__ == "__main__":
    if len(sys.argv) > 1 and os.path.exists(sys.argv[1]):
        # mode glisser-déposer : vidéo passée en argument
        out, _ = compose_sheet(sys.argv[1],
                               os.path.splitext(sys.argv[1])[0] + "_resume.png")
        print("Trombideo OK :", out)
    else:
        main()
