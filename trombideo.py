#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Trombideo — le trombinoscope d'une vidéo
=============================================================
Génère un PNG « résumé » d'une ou plusieurs vidéos : N images prises à
des instants aléatoires, disposées en grille, avec en option une vignette
2x plus grande (2x2) placée au hasard, un bandeau-titre (nom, durée,
résolution, taille), un timestamp sous chaque image et un filigrane
optionnel.

Mode batch : glisser-déposer une ou plusieurs vidéos dans la fenêtre
(nécessite tkinterdnd2) ou bouton « Ajouter des vidéos ».

Dépendances : pip install pillow opencv-python tkinterdnd2
Usage       : python trombideo.py  (ou glisser-déposer des vidéos)
"""

import json
import os
import random
import sys

import cv2
from PIL import Image, ImageDraw, ImageFont

__version__ = "1.4.0"
APP_URL = "github.com/dalbertini/Trombideo"
APP_URL_FULL = "https://github.com/dalbertini/Trombideo"

# ----------------------------------------------------------------------
# Constantes / réglages par défaut
# ----------------------------------------------------------------------
COLS = 6          # colonnes
ROWS = 4          # lignes  (4x6 = 24 cellules = 20 petites + 1 grande 2x2)
CELL_W = 320      # largeur d'une petite vignette (px)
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
FONT_SIZE_WM = 14

VIDEO_EXTS = (".avi", ".mp4", ".mkv", ".mov", ".wmv", ".webm")

# Ratios de vignette disponibles (nom -> cell_h correspondant pour CELL_W)
RATIOS = {"16:9": round(CELL_W * 9 / 16),
           "4:3": round(CELL_W * 3 / 4),
           "1:1": CELL_W}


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
# (ou grille uniforme si big=False)
# ----------------------------------------------------------------------
def build_slots(rows, cols, big=True):
    """Renvoie (big_slot, small_slots) en coordonnées (row, col)."""
    if not big:
        return None, [(r, c) for r in range(rows) for c in range(cols)]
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
def compose_sheet(video_path, out_path, rows=ROWS, cols=COLS, ratio="16:9",
                  big=True, watermark=True, seed=None, progress=None):
    if seed is not None:
        random.seed(seed)
    cell_h = RATIOS[ratio]
    meta = read_metadata(video_path)
    big, smalls = build_slots(rows, cols, big=big)
    n_total = len(smalls) + (1 if big else 0)
    cell_wh = (CELL_W, cell_h)
    big_wh = (CELL_W * 2 + GAP, cell_h * 2 + GAP)

    width = MARGIN + cols * CELL_W + (cols - 1) * GAP + MARGIN
    height = BANNER_H + rows * (cell_h + TS_H) + (rows - 1) * GAP + MARGIN

    sheet = Image.new("RGB", (width, height), BG)
    draw = ImageDraw.Draw(sheet)
    f_title = get_font(FONT_SIZE_TITLE, bold=True)
    f_meta = get_font(FONT_SIZE_META)
    f_ts = get_font(FONT_SIZE_TS)
    f_wm = get_font(FONT_SIZE_WM)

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
        x = MARGIN + c * (CELL_W + GAP)
        y = BANNER_H + r * (cell_h + TS_H + GAP)
        sheet.paste(img, (x, y))
        tw = draw.textlength(stamp(t), font=f_ts)
        draw.text((x + (size_wh[0] - tw) / 2, y + size_wh[1]),
                  stamp(t), font=f_ts, fill=(160, 160, 170))

    # grande vignette (si activée) : instant aléatoire, cellule 2x2
    i_big = random.randrange(n_total) if big else -1
    if big:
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

    # --- Filigrane optionnel -------------------------------------------
    if watermark:
        wm = f"Généré par Trombideo · {APP_URL}"
        tw = draw.textlength(wm, font=f_wm)
        draw.text((width - tw - MARGIN, height - 22), wm,
                  font=f_wm, fill=(110, 110, 120))

    sheet.save(out_path, "PNG")
    return out_path, meta


# ----------------------------------------------------------------------
# Dossier de l'application (script OU exe PyInstaller) + réglages
# ----------------------------------------------------------------------
def app_dir():
    """Dossier du script, ou de l'exe si compilé avec PyInstaller."""
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


SETTINGS_FILE = os.path.join(app_dir(), "trombideo_settings.json")


def load_settings():
    try:
        with open(SETTINGS_FILE, encoding="utf-8") as fh:
            return json.load(fh)
    except Exception:
        return {}


def save_settings(settings):
    try:
        with open(SETTINGS_FILE, "w", encoding="utf-8") as fh:
            json.dump(settings, fh, ensure_ascii=False, indent=2)
    except Exception:
        pass


# ----------------------------------------------------------------------
# Logo fantôme (état vide de la zone de dépôt) : logo atténué à 40 %
# ----------------------------------------------------------------------
def load_ghost_logo(width=150, opacity=0.4):
    """Renvoie le logo atténué (PIL RGBA) ou None si introuvable."""
    try:
        from PIL import Image
        path = os.path.join(app_dir(), "logo_github.png")
        if not os.path.exists(path):
            return None
        img = Image.open(path).convert("RGBA")
        r = width / img.width
        img = img.resize((width, max(1, int(img.height * r))), Image.LANCZOS)
        alpha = img.getchannel("A").point(lambda v: int(v * opacity))
        img.putalpha(alpha)
        return img
    except Exception:
        return None


# ----------------------------------------------------------------------
# Info-bulle (chemin complet au survol de la liste)
# ----------------------------------------------------------------------
class Tooltip:
    """Petite info-bulle attachée à un widget, texte fourni par une fonction."""

    def __init__(self, widget, text_func):
        import tkinter as tk
        self.tk = tk
        self.widget = widget
        self.text_func = text_func
        self.tip = None
        widget.bind("<Enter>", self._motion)
        widget.bind("<Leave>", self._leave)
        widget.bind("<Motion>", self._motion)

    def _motion(self, event):
        txt = self.text_func(event)
        if not txt:
            self._leave()
            return
        if self.tip is None:
            self.tip = self.tk.Toplevel(self.widget)
            self.tip.overrideredirect(True)
            self.tip.attributes("-topmost", True)
            self.label = self.tk.Label(self.tip, text=txt, bg="#101014",
                                       fg="#ebebf0", padx=8, pady=4,
                                       relief="solid", borderwidth=1)
            self.label.pack()
        else:
            self.label.config(text=txt)
        self.tip.geometry(f"+{event.x_root + 12}+{event.y_root + 18}")

    def _leave(self, event=None):
        if self.tip:
            self.tip.destroy()
            self.tip = None


# ----------------------------------------------------------------------
# Interface graphique Tkinter
# ----------------------------------------------------------------------
def main():
    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk
    import webbrowser

    # glisser-deposer optionnel (pip install tkinterdnd2)
    try:
        from tkinterdnd2 import TkinterDnD, DND_FILES
        root = TkinterDnD.Tk()
        dnd_ok = True
    except ImportError:
        root = tk.Tk()
        dnd_ok = False

    root.title(f"Trombideo v{__version__} — le trombinoscope de vos vidéos")
    root.geometry("580x560")

    # style ttk sombre pour les Checkbutton
    tstyle = ttk.Style()
    tstyle.configure("Trom.TCheckbutton", background="#1c1c22",
                     foreground="#ebebf0", focuscolor="#1c1c22")
    tstyle.map("Trom.TCheckbutton",
               background=[("active", "#1c1c22")],
               indicatorcolor=[("selected", "#5aa0ff"), ("!selected", "#3a3a44")])
    root.configure(bg="#1c1c22")

    style = {"bg": "#1c1c22", "fg": "#ebebf0"}      # labels
    fstyle = {"bg": "#1c1c22"}                        # frames (pas de "fg")

    # --- Liste des vidéos (batch) ---------------------------------------
    tk.Label(root, text="Vidéos sources :", **style).pack(anchor="w",
                                                          padx=16,
                                                          pady=(12, 2))
    files = []

    list_frame = tk.Frame(root, **fstyle)
    list_frame.pack(padx=16, fill="both", expand=True)
    listbox = tk.Listbox(list_frame, selectmode=tk.EXTENDED, height=5,
                         bg="#26262e", fg="#ebebf0", relief="flat",
                         highlightthickness=1,
                         highlightbackground="#3a3a44")
    scrollbar = tk.Scrollbar(list_frame, command=listbox.yview)
    listbox.config(yscrollcommand=scrollbar.set)
    listbox.pack(side="left", fill="both", expand=True)
    scrollbar.pack(side="right", fill="y")

    # info-bulle : chemin complet, uniquement sur la ligne survolée
    def hovered_path(event):
        idx = listbox.nearest(event.y)
        if idx < 0 or idx >= len(files):
            return None
        bbox = listbox.bbox(idx)          # (x, y, w, h) de la ligne visible
        if not bbox:
            return None
        by, bh = bbox[1], bbox[3]
        if not (by <= event.y <= by + bh):
            return None                  # curseur dans la zone vide
        return files[idx]

    Tooltip(listbox, hovered_path)

    # --- Logo fantôme + texte (état vide) --------------------------------
    drop_hint = drop_text = None
    ghost_img = load_ghost_logo()
    if ghost_img:
        try:
            from PIL import ImageTk
            root._ghost = ImageTk.PhotoImage(ghost_img)
            drop_hint = tk.Label(list_frame, image=root._ghost, bg="#26262e",
                                 relief="flat")
        except Exception:
            drop_hint = None
    drop_text = tk.Label(list_frame, text="Glissez vos vidéos ici (ou "
                          "« Ajouter des vidéos »)", bg="#26262e",
                         fg="#6a6a78", relief="flat")

    def refresh_list():
        listbox.delete(0, tk.END)
        for f in files:
            listbox.insert(tk.END, os.path.basename(f))
        btn_gen.config(state=tk.NORMAL if files else tk.DISABLED)
        if files:
            if drop_hint:
                drop_hint.place_forget()
            drop_text.place_forget()
        else:
            if drop_hint:
                drop_hint.place(in_=listbox, relx=0.5, rely=0.42,
                                anchor="center")
            drop_text.place(in_=listbox, relx=0.5, rely=0.82,
                            anchor="center")

    def add_videos(paths):
        added = 0
        for p in paths:
            if os.path.isfile(p) and p.lower().endswith(VIDEO_EXTS) \
                    and p not in files:
                files.append(p)
                added += 1
            elif os.path.isdir(p):
                for name in sorted(os.listdir(p)):
                    q = os.path.join(p, name)
                    if os.path.isfile(q) and q.lower().endswith(VIDEO_EXTS) \
                            and q not in files:
                        files.append(q)
                        added += 1
        refresh_list()
        status.config(text=f"{len(files)} vidéo(s) dans la liste"
                           + ("" if dnd_ok else
                              "  ·  glisser-déposer : pip install tkinterdnd2"))

    btn_frame = tk.Frame(root, **fstyle)
    btn_frame.pack(padx=16, pady=4, fill="x")
    tk.Button(btn_frame, text="Ajouter des vidéos...",
              command=lambda: add_videos(filedialog.askopenfilenames(
                  filetypes=[("Vidéos", " ".join("*" + e for e in VIDEO_EXTS)),
                             ("Tous les fichiers", "*.*")]))
              ).pack(side="left")
    def remove_selected():
        for i in reversed(listbox.curselection()):
            del files[i]
        refresh_list()

    tk.Button(btn_frame, text="Retirer",
              command=remove_selected).pack(side="left", padx=8)
    tk.Button(btn_frame, text="Vider",
              command=lambda: (files.clear(), refresh_list())
              ).pack(side="left", padx=8)

    def drop(event):
        # TkinterDnD : les chemins avec espaces sont entoures d'accolades
        import shlex
        try:
            paths = shlex.split(event.data)
        except ValueError:
            paths = [event.data]
        add_videos(paths)

    if dnd_ok:
        for widget in (listbox, btn_frame):
            widget.drop_target_register(DND_FILES)
            widget.dnd_bind("<<Drop>>", drop)

    # --- Grille / ratio / options ------------------------------------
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
    tk.Label(grid_frame, text="Ratio :", **style).grid(row=0, column=4,
                                                       padx=(14, 2))
    ratio_var = tk.StringVar(value="16:9")
    ttk.Combobox(grid_frame, textvariable=ratio_var, width=5,
                 values=list(RATIOS.keys())).grid(row=0, column=5, padx=4)

    opts_frame = tk.Frame(root, **fstyle)
    opts_frame.pack(padx=16, pady=6, fill="x")
    big_var = tk.BooleanVar(value=True)
    ttk.Checkbutton(opts_frame, text="Grande vignette 2x (bloc 2x2 aléatoire)",
                    variable=big_var, style="Trom.TCheckbutton"
                    ).pack(side="left")
    wm_var = tk.BooleanVar(value=True)
    ttk.Checkbutton(opts_frame, text="Filigrane Trombideo",
                    variable=wm_var, style="Trom.TCheckbutton"
                    ).pack(side="left", padx=(14, 0))

    seed_frame = tk.Frame(root, **fstyle)
    seed_frame.pack(padx=16, pady=6, fill="x")
    tk.Label(seed_frame, text="Graine aléatoire (optionnel, "
             "vide = nouveau tirage à chaque fois) :", **style).pack(side="left")
    seed_var = tk.StringVar()
    tk.Entry(seed_frame, textvariable=seed_var, width=10).pack(side="left",
                                                               padx=8)

    out_frame = tk.Frame(root, **fstyle)
    out_frame.pack(padx=16, pady=6, fill="x")
    tk.Label(out_frame, text="Dossier de sortie :", **style).pack(side="left")
    out_var = tk.StringVar(value="")     # vide = à côté de chaque vidéo
    tk.Entry(out_frame, textvariable=out_var, width=40).pack(side="left",
                                                             padx=8)
    tk.Button(out_frame, text="...",
              command=lambda: out_var.set(
                  filedialog.askdirectory())).pack(side="left")

    # --- Réglages mémorisés (chargement / sauvegarde) ---------------------
    saved = load_settings()
    if saved:
        try:
            cols_var.set(saved.get("cols", COLS))
            rows_var.set(saved.get("rows", ROWS))
            ratio_var.set(saved.get("ratio", "16:9"))
            big_var.set(saved.get("big", True))
            wm_var.set(saved.get("watermark", True))
            out_var.set(saved.get("out_dir", ""))
        except Exception:
            pass

    def save_current_settings():
        save_settings({"cols": cols_var.get(), "rows": rows_var.get(),
                       "ratio": ratio_var.get(), "big": big_var.get(),
                       "watermark": wm_var.get(),
                       "out_dir": out_var.get()})

    def on_close():
        save_current_settings()
        root.destroy()

    root.protocol("WM_DELETE_WINDOW", on_close)

    status = tk.Label(root, text="Prêt" if dnd_ok else
                      "Prêt · glisser-déposer désactivé : pip install "
                      "tkinterdnd2", **style)
    status.pack(fill="x", padx=16)
    bar = ttk.Progressbar(root, mode="determinate")
    bar.pack(fill="x", padx=16, pady=4)

    def run():
        if not files:
            messagebox.showerror("Erreur", "Ajoutez d'abord des vidéos.")
            return
        seed = seed_var.get().strip()
        seed = int(seed) if seed.isdigit() else None
        out_dir = out_var.get().strip()
        if out_dir and not os.path.isdir(out_dir):
            messagebox.showerror("Erreur", "Dossier de sortie invalide.")
            return
        n_cells = rows_var.get() * cols_var.get()
        n_total = n_cells - 3 if big_var.get() else n_cells
        done, errors = [], []
        for i, video in enumerate(files):
            status.config(text=f"Fichier {i + 1}/{len(files)} : "
                               f"{os.path.basename(video)}")
            bar.config(maximum=n_total)
            bar.config(value=0)
            root.update_idletasks()
            stem = os.path.splitext(os.path.basename(video))[0]
            out = (os.path.join(out_dir, stem + "_resume.png") if out_dir
                   else os.path.splitext(video)[0] + "_resume.png")
            try:
                def progress(msg):
                    status.config(text=f"Fichier {i + 1}/{len(files)} : {msg}")
                    bar.step(1)
                    root.update_idletasks()

                compose_sheet(video, out, rows=rows_var.get(),
                              cols=cols_var.get(), ratio=ratio_var.get(),
                              big=big_var.get(), watermark=wm_var.get(),
                              seed=seed, progress=progress)
                done.append(out)
            except Exception as e:
                errors.append(f"{os.path.basename(video)} : {e}")
        save_current_settings()
        if done:
            last_png[0] = done[-1]
            btn_open.config(state=tk.NORMAL)
        status.config(text=f"Terminé ✓  ({len(done)} PNG créé(s), "
                           f"{len(errors)} échec(s))")
        msg = f"{len(done)} trombinoscope(s) créé(s)."
        if errors:
            msg += "\n\nÉchecs :\n" + "\n".join(errors)
        if done and messagebox.askyesno("Terminé", msg + "\n\nOuvrir le dossier ?"):
            os.startfile(os.path.dirname(done[0]))  # Windows
        elif errors:
            messagebox.showerror("Erreurs", msg)

    gen_frame = tk.Frame(root, **fstyle)
    gen_frame.pack(pady=12)
    btn_gen = tk.Button(gen_frame, text="Générer le trombinoscope PNG",
                        command=run, bg="#2b6cb0", fg="white",
                        disabledforeground="#a9c4e4",
                        padx=10, pady=6, state=tk.DISABLED)
    btn_gen.pack(side="left")

    # bouton « Ouvrir le PNG » : activé après une génération réussie
    last_png = [None]

    def open_last_png():
        if last_png[0] and os.path.exists(last_png[0]):
            os.startfile(last_png[0])   # Windows

    btn_open = tk.Button(gen_frame, text="Ouvrir le PNG",
                         command=open_last_png, bg="#2f6f9e", fg="white",
                         disabledforeground="#6a7a92",
                         padx=10, pady=6, state=tk.DISABLED)
    btn_open.pack(side="left", padx=10)
    refresh_list()   # affiche le logo fantôme au démarrage

    footer = tk.Label(root, text=f"Trombideo v{__version__} · {APP_URL}",
                      bg="#1c1c22", fg="#6a9ce0", cursor="hand2")
    footer.pack(pady=(4, 10))
    footer.bind("<Button-1>", lambda e: webbrowser.open(APP_URL_FULL))
    root.mainloop()


if __name__ == "__main__":
    if len(sys.argv) > 1 and any(os.path.exists(a) for a in sys.argv[1:]):
        # mode glisser-déposer : une ou plusieurs vidéos en argument
        ok, fail = 0, []
        for arg in sys.argv[1:]:
            if not os.path.isfile(arg) or not arg.lower().endswith(VIDEO_EXTS):
                continue
            out = os.path.splitext(arg)[0] + "_resume.png"
            try:
                compose_sheet(arg, out)
                ok += 1
                print("Trombideo OK :", out)
            except Exception as e:
                fail.append(arg)
                print("Échec :", arg, "->", e)
        print(f"Trombideo v{__version__} : {ok} PNG créé(s), "
              f"{len(fail)} échec(s)")
    else:
        main()
