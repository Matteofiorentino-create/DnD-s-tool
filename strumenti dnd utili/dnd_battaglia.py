"""
╔══════════════════════════════════════════════════════════════╗
║          CAMPO DI BATTAGLIA D&D  —  Virtual Tabletop        ║
║  Avvia con:  python dnd_battaglia.py                         ║
╚══════════════════════════════════════════════════════════════╝

Dipendenze:
  pip install Pillow

Salvataggio automatico in  battaglia_salvataggio.json

FASI:
  SETUP    → posizioni libere, nessun limite di movimento
  BATTAGLIA → ogni token può muoversi solo di (velocità) metri per turno
              il movimento residuo è mostrato sul token e nella lista
"""

import tkinter as tk
from tkinter import filedialog, simpledialog, messagebox, colorchooser
import json, os, math
from PIL import Image, ImageTk, ImageDraw

# ─── Costanti ─────────────────────────────────────────────────────────────────
SCRIPT_DIR  = os.path.dirname(os.path.abspath(__file__))
SAVE_FILE   = os.path.join(SCRIPT_DIR, "battaglia_salvataggio.json")
CELL_PX     = 60
METERS_CELL = 1.5        # 1 cella = 1.5 metri (standard D&D 5e)
MIN_CELL    = 30
MAX_CELL    = 120

# ─── Colori ───────────────────────────────────────────────────────────────────
BG        = "#12111a"
CARD      = "#1c1b2e"
CARD2     = "#252438"
ACCENT    = "#c792ea"
GOLD      = "#f0c060"
TESTO     = "#e8e4f0"
TESTO_DIM = "#7a7590"
BTN       = "#2e2d45"
BTN_HOV   = "#3e3c5e"
GREEN     = "#30cc74"
RED       = "#e74c3c"
ORANGE    = "#e67e22"
BLUE      = "#3498db"

FASE_SETUP     = "setup"
FASE_BATTAGLIA = "battaglia"

# ─── Salvataggio ──────────────────────────────────────────────────────────────
def salva_tutto(stato):
    try:
        with open(SAVE_FILE, "w", encoding="utf-8") as f:
            json.dump(stato, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"Errore salvataggio: {e}")

def carica_tutto():
    if os.path.exists(SAVE_FILE):
        try:
            with open(SAVE_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return None

# ─── Token ────────────────────────────────────────────────────────────────────
class Token:
    _id_counter = 0

    def __init__(self, nome, velocita=9.0, tipo="giocatore",
                 img_path=None, colore="#3498db",
                 grid_x=0, grid_y=0, token_id=None,
                 iniziativa=0, size=1, metri_usati=0.0,
                 velocita_volo=0.0, velocita_scavo=0.0,
                 modalita_movimento="terra"):
        Token._id_counter += 1
        self.id               = token_id if token_id else Token._id_counter
        self.nome             = nome
        self.velocita         = float(velocita)
        self.velocita_volo    = float(velocita_volo)
        self.velocita_scavo   = float(velocita_scavo)
        # modalita_movimento: "terra" | "volo" | "scavo"
        self.modalita_movimento = modalita_movimento
        self.tipo        = tipo
        self.img_path    = img_path
        self.colore      = colore
        self.grid_x      = grid_x
        self.grid_y      = grid_y
        self.iniziativa  = int(iniziativa)
        self.size        = max(1, int(size))
        self.metri_usati = float(metri_usati)
        # flag speciali (non persistiti, si resettano a inizio turno)
        self.velocita_azzerata = False   # True = velocità bloccata a 0
        self.salto_attivo      = False   # True = prossimo click = salto libero
        # runtime
        self._canvas_ids  = []
        self._tk_img      = None
        self._start_grid  = (grid_x, grid_y)

    @property
    def velocita_attiva(self):
        """Velocità della modalità corrente di movimento."""
        if self.modalita_movimento == "volo":
            return self.velocita_volo
        elif self.modalita_movimento == "scavo":
            return self.velocita_scavo
        return self.velocita

    @property
    def ignora_terreno_difficile(self):
        """Volo e scavo ignorano il terreno difficile."""
        return self.modalita_movimento in ("volo", "scavo")

    @property
    def metri_rimasti(self):
        if self.velocita_azzerata:
            return 0.0
        return max(0.0, self.velocita_attiva - self.metri_usati)

    def reset_movimento(self):
        self.metri_usati = 0.0
        self._start_grid = (self.grid_x, self.grid_y)

    def to_dict(self):
        return {
            "id": self.id, "nome": self.nome,
            "velocita": self.velocita, "tipo": self.tipo,
            "velocita_volo": self.velocita_volo,
            "velocita_scavo": self.velocita_scavo,
            "modalita_movimento": self.modalita_movimento,
            "img_path": self.img_path, "colore": self.colore,
            "grid_x": self.grid_x, "grid_y": self.grid_y,
            "iniziativa": self.iniziativa,
            "size": self.size, "metri_usati": self.metri_usati,
        }

    @classmethod
    def from_dict(cls, d):
        t = cls(
            nome=d["nome"], velocita=d.get("velocita", 9.0),
            tipo=d.get("tipo", "giocatore"),
            img_path=d.get("img_path"), colore=d.get("colore", "#3498db"),
            grid_x=d.get("grid_x", 0), grid_y=d.get("grid_y", 0),
            token_id=d.get("id"), iniziativa=d.get("iniziativa", 0),
            size=d.get("size", 1), metri_usati=d.get("metri_usati", 0.0),
            velocita_volo=d.get("velocita_volo", 0.0),
            velocita_scavo=d.get("velocita_scavo", 0.0),
            modalita_movimento=d.get("modalita_movimento", "terra"),
        )
        Token._id_counter = max(Token._id_counter, t.id)
        return t

# ─── App ──────────────────────────────────────────────────────────────────────
class App:
    def __init__(self, root):
        self.root = root
        root.title("Campo di Battaglia D&D")
        root.configure(bg=BG)
        root.geometry("1340x820")
        root.protocol("WM_DELETE_WINDOW", self._chiudi)

        self.tokens           = []
        self.fase             = FASE_SETUP
        self.turno_idx        = 0
        self.round_num        = 1
        self.bg_path          = None
        self.mappa_w          = 20
        self.mappa_h          = 15
        self.cell_px          = CELL_PX
        self.mostra_griglia   = True
        self.mostra_misure    = True
        self._drag_token      = None
        self._drag_start_grid = None
        self._drag_ox         = 0
        self._drag_oy         = 0
        self._selected        = None
        self._pan_start       = None
        self._offset_x        = 0
        self._offset_y        = 0
        self._bg_photo        = None
        self._token_imgs      = {}
        # Terreni difficili: set di (col, row)
        self.terreni_difficili: set = set()
        self._terreno_mode    = False   # True = click su cella aggiunge/rimuove terreno
        # Snapshot turno per Ctrl+Z
        self._turno_snapshot  = None   # (grid_x, grid_y, metri_usati)
        # Spinta fuori turno
        self._spinta_token    = None
        self._lbl_spinta      = None

        self._carica_stato()
        self._build_ui()
        self._disegna_tutto()

    # ══════════════════════════════════════════════════════════════════════════
    # UI
    # ══════════════════════════════════════════════════════════════════════════
    def _build_ui(self):
        # Contenitore esterno fisso
        self._panel_outer = tk.Frame(self.root, bg=CARD, width=280)
        self._panel_outer.pack(side="left", fill="y")
        self._panel_outer.pack_propagate(False)

        # Canvas scrollabile + scrollbar verticale
        self._panel_canvas = tk.Canvas(self._panel_outer, bg=CARD,
                                        highlightthickness=0, width=260)
        self._panel_sb = tk.Scrollbar(self._panel_outer, orient="vertical",
                                       command=self._panel_canvas.yview)
        self._panel_canvas.configure(yscrollcommand=self._panel_sb.set)
        self._panel_sb.pack(side="right", fill="y")
        self._panel_canvas.pack(side="left", fill="both", expand=True)

        # Frame interno (il vero "panel")
        self.panel = tk.Frame(self._panel_canvas, bg=CARD)
        self._panel_win = self._panel_canvas.create_window(
            (0, 0), window=self.panel, anchor="nw")

        def _on_panel_configure(e):
            self._panel_canvas.configure(
                scrollregion=self._panel_canvas.bbox("all"))
        def _on_canvas_configure(e):
            self._panel_canvas.itemconfig(self._panel_win, width=e.width)
        self.panel.bind("<Configure>", _on_panel_configure)
        self._panel_canvas.bind("<Configure>", _on_canvas_configure)

        # Rotella del mouse sul pannello
        def _panel_wheel(e):
            if e.num == 4 or (hasattr(e, "delta") and e.delta > 0):
                self._panel_canvas.yview_scroll(-1, "units")
            else:
                self._panel_canvas.yview_scroll(1, "units")
        for w in (self._panel_canvas, self._panel_outer):
            w.bind("<MouseWheel>", _panel_wheel)
            w.bind("<Button-4>",   _panel_wheel)
            w.bind("<Button-5>",   _panel_wheel)
        self.panel.bind("<MouseWheel>", _panel_wheel)
        self.panel.bind("<Button-4>",   _panel_wheel)
        self.panel.bind("<Button-5>",   _panel_wheel)

        # ── FASE ──────────────────────────────────────────────────────────────
        self._section(self.panel, "FASE DI GIOCO")
        fbox = tk.Frame(self.panel, bg=CARD2, highlightthickness=2,
                        highlightbackground=GOLD)
        fbox.pack(fill="x", padx=10, pady=4)
        self.lbl_fase = tk.Label(fbox, text="",
                                  font=("Georgia", 13, "bold"),
                                  bg=CARD2, fg=GOLD, pady=6)
        self.lbl_fase.pack()
        self.lbl_fase_desc = tk.Label(fbox, text="",
                                       font=("Georgia", 8, "italic"),
                                       bg=CARD2, fg=TESTO_DIM, wraplength=240)
        self.lbl_fase_desc.pack(pady=(0, 6))

        self._btn(self.panel, "⚔  INIZIA BATTAGLIA",
                  self._inizia_battaglia).pack(fill="x", padx=10, pady=2)
        self._btn(self.panel, "↩  Torna al Setup",
                  self._torna_setup, fg=TESTO_DIM).pack(fill="x", padx=10, pady=1)
        self._btn(self.panel, "🎲  Tracker Iniziativa",
                  self._apri_iniziativa, fg=ACCENT).pack(fill="x", padx=10, pady=1)

        self._divider(self.panel)

        # ── SETUP BATTAGLIA ───────────────────────────────────────────────────
        self._section(self.panel, "SETUP BATTAGLIA")
        self._btn(self.panel, "💾  Salva Setup Battaglia",
                  self._salva_setup, fg=GREEN).pack(fill="x", padx=10, pady=2)
        self._btn(self.panel, "📂  Carica Setup Battaglia",
                  self._carica_setup, fg=BLUE).pack(fill="x", padx=10, pady=2)

        self._divider(self.panel)

        # ── MAPPA ─────────────────────────────────────────────────────────────
        self._section(self.panel, "MAPPA")
        self._btn(self.panel, "Carica immagine di sfondo",
                  self._carica_sfondo).pack(fill="x", padx=10, pady=2)

        f2 = tk.Frame(self.panel, bg=CARD); f2.pack(fill="x", padx=10, pady=2)
        tk.Label(f2, text="Dimensioni (celle  L × H)", bg=CARD,
                 fg=TESTO_DIM, font=("Georgia", 9)).pack(anchor="w")
        row = tk.Frame(f2, bg=CARD); row.pack(fill="x")
        self.var_w = tk.IntVar(value=self.mappa_w)
        self.var_h = tk.IntVar(value=self.mappa_h)
        tk.Spinbox(row, from_=5, to=80, textvariable=self.var_w,
                   width=5, font=("Consolas", 11), bg=CARD2, fg=TESTO,
                   buttonbackground=BTN, relief="flat",
                   command=self._aggiorna_mappa).pack(side="left")
        tk.Label(row, text=" ×", bg=CARD, fg=TESTO).pack(side="left")
        tk.Spinbox(row, from_=5, to=80, textvariable=self.var_h,
                   width=5, font=("Consolas", 11), bg=CARD2, fg=TESTO,
                   buttonbackground=BTN, relief="flat",
                   command=self._aggiorna_mappa).pack(side="left", padx=4)

        f3 = tk.Frame(self.panel, bg=CARD); f3.pack(fill="x", padx=10, pady=2)
        tk.Label(f3, text=f"Zoom  (1 cella = {METERS_CELL} m)",
                 bg=CARD, fg=TESTO_DIM, font=("Georgia", 9)).pack(anchor="w")
        self.zoom_var = tk.IntVar(value=self.cell_px)
        tk.Scale(f3, from_=MIN_CELL, to=MAX_CELL, orient="horizontal",
                 variable=self.zoom_var, command=self._zoom_changed,
                 bg=CARD, fg=TESTO, troughcolor=CARD2,
                 highlightthickness=0, bd=0).pack(fill="x")

        f4 = tk.Frame(self.panel, bg=CARD); f4.pack(fill="x", padx=10, pady=2)
        self.var_griglia = tk.BooleanVar(value=self.mostra_griglia)
        self.var_misure  = tk.BooleanVar(value=self.mostra_misure)
        tk.Checkbutton(f4, text="Griglia", variable=self.var_griglia,
                       bg=CARD, fg=TESTO, selectcolor=CARD2,
                       activebackground=CARD, activeforeground=TESTO,
                       command=self._disegna_tutto).pack(side="left")
        tk.Checkbutton(f4, text="Misure (metri)", variable=self.var_misure,
                       bg=CARD, fg=TESTO, selectcolor=CARD2,
                       activebackground=CARD, activeforeground=TESTO,
                       command=self._disegna_tutto).pack(side="left", padx=8)

        self._divider(self.panel)

        # ── TERRENO DIFFICILE ─────────────────────────────────────────────────
        self._section(self.panel, "TERRENO DIFFICILE")
        self._btn_terreno = self._btn(self.panel, "✎ Disegna terreno difficile",
                  self._toggle_terreno_mode)
        self._btn_terreno.pack(fill="x", padx=10, pady=2)
        self._btn(self.panel, "🗑 Cancella tutto il terreno",
                  self._cancella_terreno, fg=TESTO_DIM).pack(fill="x", padx=10, pady=1)
        self.lbl_terreno_mode = tk.Label(self.panel, text="",
                                          font=("Georgia", 8, "italic"),
                                          bg=CARD, fg=ORANGE, wraplength=240)
        self.lbl_terreno_mode.pack(padx=10)

        self._divider(self.panel)

        # ── TOKEN ─────────────────────────────────────────────────────────────
        self._section(self.panel, "AGGIUNGI TOKEN")
        trow = tk.Frame(self.panel, bg=CARD); trow.pack(fill="x", padx=10, pady=2)
        self._btn(trow, "+ Giocatore",
                  lambda: self._nuovo_token("giocatore")).pack(side="left", expand=True, fill="x", padx=1)
        self._btn(trow, "+ Mostro",
                  lambda: self._nuovo_token("mostro")).pack(side="left", expand=True, fill="x", padx=1)
        self._btn(trow, "+ NPC",
                  lambda: self._nuovo_token("npc")).pack(side="left", expand=True, fill="x", padx=1)

        self._divider(self.panel)

        # ── TURNI ─────────────────────────────────────────────────────────────
        self._section(self.panel, "TURNI")
        f6 = tk.Frame(self.panel, bg=CARD); f6.pack(fill="x", padx=10, pady=2)
        self.lbl_round = tk.Label(f6, text=f"Round {self.round_num}",
                                   font=("Georgia", 14, "bold"), bg=CARD, fg=GOLD)
        self.lbl_round.pack()
        self.lbl_turno = tk.Label(f6, text="—",
                                   font=("Georgia", 11, "italic"),
                                   bg=CARD, fg=ACCENT, wraplength=240)
        self.lbl_turno.pack(pady=2)
        self.lbl_mov = tk.Label(f6, text="",
                                 font=("Consolas", 10, "bold"), bg=CARD, fg=GREEN)
        self.lbl_mov.pack()

        trow2 = tk.Frame(self.panel, bg=CARD); trow2.pack(fill="x", padx=10, pady=4)
        self._btn(trow2, "◀  Prec",
                  self._turno_prec, w=9).pack(side="left", expand=True, fill="x", padx=1)
        self._btn(trow2, "Succ  ▶",
                  self._turno_succ, w=9).pack(side="left", expand=True, fill="x", padx=1)
        self._btn(self.panel, "↺  Reimposta turni",
                  self._reset_turni, fg=TESTO_DIM).pack(fill="x", padx=10, pady=1)

        self._divider(self.panel)

        # ── LISTA COMBATTENTI ─────────────────────────────────────────────────
        self._section(self.panel, "COMBATTENTI  (per iniziativa)")
        cont = tk.Frame(self.panel, bg=CARD)
        cont.pack(fill="both", expand=True, padx=6, pady=4)
        self.cv_lista = tk.Canvas(cont, bg=CARD, highlightthickness=0)
        sb = tk.Scrollbar(cont, orient="vertical", command=self.cv_lista.yview)
        self.cv_lista.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.cv_lista.pack(side="left", fill="both", expand=True)
        self.fr_lista = tk.Frame(self.cv_lista, bg=CARD)
        self._win_lista = self.cv_lista.create_window(
            (0, 0), window=self.fr_lista, anchor="nw")
        self.fr_lista.bind("<Configure>",
            lambda e: self.cv_lista.configure(
                scrollregion=self.cv_lista.bbox("all")))
        self.cv_lista.bind("<Configure>",
            lambda e: self.cv_lista.itemconfig(self._win_lista, width=e.width))

        # ── CANVAS mappa ──────────────────────────────────────────────────────
        self.canvas = tk.Canvas(self.root, bg="#1a1a2e",
                                cursor="crosshair", highlightthickness=0)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.canvas.bind("<ButtonPress-1>",    self._on_click)
        self.canvas.bind("<B1-Motion>",        self._on_drag)
        self.canvas.bind("<ButtonRelease-1>",  self._on_release)
        self.canvas.bind("<ButtonPress-3>",    self._on_right_click)
        self.canvas.bind("<ButtonPress-2>",    self._pan_middle_press)
        self.canvas.bind("<B2-Motion>",        self._pan_move)
        self.canvas.bind("<ButtonRelease-2>",  lambda e: self._disegna_tutto())
        self.canvas.bind("<MouseWheel>",       self._on_wheel)
        self.canvas.bind("<Button-4>",         self._on_wheel)
        self.canvas.bind("<Button-5>",         self._on_wheel)
        self.root.bind("<Control-z>",          self._ctrl_z)
        # Spazio + tasto sinistro = pan in qualsiasi modalita
        self._space_held   = False
        self._pan_pending = False
        self.root.bind("<KeyPress-space>",   self._space_press)
        self.root.bind("<KeyRelease-space>", self._space_release)

        self._aggiorna_label_fase()

    # ── helpers ───────────────────────────────────────────────────────────────
    def _section(self, parent, testo):
        tk.Label(parent, text=testo, font=("Georgia", 9, "bold"),
                 bg=CARD, fg=GOLD, anchor="w").pack(fill="x", padx=10, pady=(8, 1))

    def _divider(self, parent):
        tk.Frame(parent, bg=CARD2, height=1).pack(fill="x", padx=8, pady=4)

    def _btn(self, parent, testo, cmd, w=None, fg=None, color=None):
        kw = dict(text=testo, command=cmd, font=("Georgia", 10),
                  bg=color or BTN, fg=fg or TESTO,
                  activebackground=BTN_HOV, activeforeground=TESTO,
                  relief="flat", bd=0,
                  highlightbackground=CARD2, highlightthickness=1,
                  cursor="hand2", pady=5)
        if w: kw["width"] = w
        b = tk.Button(parent, **kw)
        b.bind("<Enter>",           lambda e: b.config(bg=BTN_HOV))
        b.bind("<Leave>",           lambda e: b.config(bg=color or BTN))
        b.bind("<ButtonPress-1>",   lambda e: b.config(bg=CARD2))
        b.bind("<ButtonRelease-1>", lambda e: b.config(bg=BTN_HOV))
        return b

    # ══════════════════════════════════════════════════════════════════════════
    # Stato
    # ══════════════════════════════════════════════════════════════════════════
    def _carica_stato(self):
        d = carica_tutto()
        if not d: return
        self.mappa_w        = d.get("mappa_w", 20)
        self.mappa_h        = d.get("mappa_h", 15)
        self.cell_px        = d.get("cell_px", CELL_PX)
        self.round_num      = d.get("round_num", 1)
        self.turno_idx      = d.get("turno_idx", 0)
        self.bg_path        = d.get("bg_path")
        self.fase           = d.get("fase", FASE_SETUP)
        self.mostra_griglia = d.get("mostra_griglia", True)
        self.mostra_misure  = d.get("mostra_misure", True)
        self._offset_x      = d.get("offset_x", 0)
        self._offset_y      = d.get("offset_y", 0)
        self.terreni_difficili = set(tuple(c) for c in d.get("terreni_difficili", []))
        for td in d.get("tokens", []):
            self.tokens.append(Token.from_dict(td))

    def _salva_stato(self):
        salva_tutto({
            "mappa_w": self.mappa_w, "mappa_h": self.mappa_h,
            "cell_px": self.cell_px, "round_num": self.round_num,
            "turno_idx": self.turno_idx, "bg_path": self.bg_path,
            "fase": self.fase,
            "mostra_griglia": self.mostra_griglia,
            "mostra_misure":  self.mostra_misure,
            "offset_x": self._offset_x, "offset_y": self._offset_y,
            "terreni_difficili": list(self.terreni_difficili),
            "tokens": [t.to_dict() for t in self.tokens],
        })

    def _salva_setup(self):
        """Salva il setup corrente (token, sfondo, terreno) nella cartella setup/."""
        setup_dir = os.path.join(SCRIPT_DIR, "setup")
        os.makedirs(setup_dir, exist_ok=True)

        nome = simpledialog.askstring(
            "Salva Setup",
            "Nome del setup da salvare:",
            parent=self.root)
        if not nome or not nome.strip():
            return
        nome = nome.strip()
        safe = "".join(c for c in nome if c.isalnum() or c in " _-").strip()
        if not safe:
            return

        path = os.path.join(setup_dir, f"{safe}.json")
        dati = {
            "nome_setup": nome,
            "mappa_w": self.mappa_w,
            "mappa_h": self.mappa_h,
            "cell_px": self.cell_px,
            "bg_path": self.bg_path,
            "mostra_griglia": self.mostra_griglia,
            "mostra_misure":  self.mostra_misure,
            "offset_x": self._offset_x,
            "offset_y": self._offset_y,
            "terreni_difficili": list(self.terreni_difficili),
            "tokens": [t.to_dict() for t in self.tokens],
        }
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(dati, f, ensure_ascii=False, indent=2)
        except Exception as ex:
            print(f"Errore salvataggio setup: {ex}")

    def _carica_setup(self):
        """Mostra i setup salvati e permette di caricarne uno."""
        setup_dir = os.path.join(SCRIPT_DIR, "setup")
        os.makedirs(setup_dir, exist_ok=True)

        files = [f for f in os.listdir(setup_dir) if f.endswith(".json")]
        if not files:
            return

        dlg = tk.Toplevel(self.root)
        dlg.title("Carica Setup")
        dlg.configure(bg=BG)
        dlg.resizable(False, False)
        dlg.grab_set()

        tk.Label(dlg, text="Seleziona un setup da caricare:",
                 bg=BG, fg=TESTO, font=("Georgia", 11, "bold")).pack(padx=16, pady=(14, 4))

        lb = tk.Listbox(dlg, bg=CARD2, fg=TESTO, selectbackground=ACCENT,
                        font=("Georgia", 11), width=36, height=min(len(files), 14),
                        relief="flat", highlightthickness=0)
        lb.pack(padx=16, pady=4)

        nomi_file = sorted(files)
        for fn in nomi_file:
            try:
                with open(os.path.join(setup_dir, fn), encoding="utf-8") as f:
                    d = json.load(f)
                label = d.get("nome_setup", fn[:-5])
            except Exception:
                label = fn[:-5]
            lb.insert(tk.END, label)

        chosen = [None]

        def _conferma():
            sel = lb.curselection()
            if not sel:
                return
            chosen[0] = nomi_file[sel[0]]
            dlg.destroy()

        def _elimina():
            sel = lb.curselection()
            if not sel:
                return
            fn = nomi_file[sel[0]]
            if messagebox.askyesno("Elimina", f"Eliminare il setup «{lb.get(sel[0])}»?",
                                   parent=dlg):
                try:
                    os.remove(os.path.join(setup_dir, fn))
                except Exception:
                    pass
                dlg.destroy()
                self._carica_setup()
            return

        brow = tk.Frame(dlg, bg=BG)
        brow.pack(pady=10)
        tk.Button(brow, text="✓  Carica", command=_conferma,
                  bg=GREEN, fg="#000", font=("Georgia", 11, "bold"),
                  relief="flat", padx=14, pady=6, cursor="hand2").pack(side="left", padx=4)
        tk.Button(brow, text="🗑  Elimina", command=_elimina,
                  bg=BTN, fg=RED, font=("Georgia", 10),
                  relief="flat", padx=10, pady=6, cursor="hand2").pack(side="left", padx=4)
        tk.Button(brow, text="✕  Annulla", command=dlg.destroy,
                  bg=BTN, fg=TESTO, font=("Georgia", 10),
                  relief="flat", padx=10, pady=6, cursor="hand2").pack(side="left", padx=4)

        dlg.wait_window()

        if not chosen[0]:
            return

        path = os.path.join(setup_dir, chosen[0])
        try:
            with open(path, encoding="utf-8") as f:
                dati = json.load(f)
        except Exception as ex:
            print(f"Errore caricamento setup: {ex}")
            return

        self.tokens = [Token.from_dict(td) for td in dati.get("tokens", [])]
        self.mappa_w        = dati.get("mappa_w", 20)
        self.mappa_h        = dati.get("mappa_h", 15)
        self.cell_px        = dati.get("cell_px", CELL_PX)
        self.bg_path        = dati.get("bg_path")
        self.mostra_griglia = dati.get("mostra_griglia", True)
        self.mostra_misure  = dati.get("mostra_misure", True)
        self._offset_x      = dati.get("offset_x", 0)
        self._offset_y      = dati.get("offset_y", 0)
        self.terreni_difficili = set(tuple(c) for c in dati.get("terreni_difficili", []))
        self.fase      = FASE_SETUP
        self.turno_idx = 0
        self.round_num = 1
        self._selected = None
        self._drag_token = None
        self._turno_snapshot = None
        self.var_w.set(self.mappa_w)
        self.var_h.set(self.mappa_h)
        self.zoom_var.set(self.cell_px)
        self.var_griglia.set(self.mostra_griglia)
        self.var_misure.set(self.mostra_misure)
        self._aggiorna_label_fase()
        self._salva_stato()
        self._disegna_tutto()

    def _chiudi(self):
        self._salva_stato()
        self.root.destroy()

    # ══════════════════════════════════════════════════════════════════════════
    # Fasi
    # ══════════════════════════════════════════════════════════════════════════
    def _inizia_battaglia(self):
        if not self.tokens:
            return
        self.fase      = FASE_BATTAGLIA
        self.turno_idx = 0
        self.round_num = 1
        self._turno_snapshot = None
        for t in self.tokens:
            t.reset_movimento()
        self._aggiorna_label_fase()
        self._salva_stato()
        self._disegna_tutto()

    def _torna_setup(self):
        self.fase = FASE_SETUP
        self._turno_snapshot = None
        for t in self.tokens:
            t.reset_movimento()
        self._aggiorna_label_fase()
        self._salva_stato()
        self._disegna_tutto()

    def _aggiorna_label_fase(self):
        if self.fase == FASE_SETUP:
            self.lbl_fase.config(text="  SETUP  ", fg=ORANGE)
            self.lbl_fase_desc.config(
                text="Posiziona i token liberamente.\nNessun limite di movimento.")
        else:
            self.lbl_fase.config(text="  BATTAGLIA  ", fg=RED)
            self.lbl_fase_desc.config(
                text="Clicca il token di turno per selezionarlo,\npoi clicca una cella adiacente per muoverti.\n[Ctrl+Z] annulla il movimento del turno.")

    # ══════════════════════════════════════════════════════════════════════════
    # Mappa e disegno
    # ══════════════════════════════════════════════════════════════════════════
    def _aggiorna_mappa(self):
        self.mappa_w = self.var_w.get()
        self.mappa_h = self.var_h.get()
        self._disegna_tutto()

    def _zoom_changed(self, val):
        self.cell_px = int(val)
        self._disegna_tutto()

    def _carica_sfondo(self):
        path = filedialog.askopenfilename(
            title="Sfondo mappa",
            filetypes=[("Immagini", "*.png *.jpg *.jpeg *.bmp *.gif *.webp"),
                       ("Tutti", "*.*")])
        if path:
            self.bg_path = path
            self._disegna_tutto()

    def _disegna_tutto(self):
        c  = self.canvas
        cp = self.cell_px
        ox = self._offset_x
        oy = self._offset_y
        W  = self.mappa_w * cp
        H  = self.mappa_h * cp

        self.mostra_griglia = self.var_griglia.get()
        self.mostra_misure  = self.var_misure.get()

        c.delete("all")

        # Sfondo
        if self.bg_path and os.path.exists(self.bg_path):
            try:
                img = Image.open(self.bg_path).resize((W, H), Image.LANCZOS)
                self._bg_photo = ImageTk.PhotoImage(img)
                c.create_image(ox, oy, anchor="nw", image=self._bg_photo)
            except Exception:
                self._sfondo_default(c, cp, ox, oy)
        else:
            self._sfondo_default(c, cp, ox, oy)

        # Range movimento (solo battaglia)
        if self.fase == FASE_BATTAGLIA:
            self._disegna_range(c, cp, ox, oy)

        # Griglia
        if self.mostra_griglia:
            for col in range(self.mappa_w + 1):
                x = ox + col * cp
                c.create_line(x, oy, x, oy + H,
                              fill="#8888bb", width=1)
            for row in range(self.mappa_h + 1):
                y = oy + row * cp
                c.create_line(ox, y, ox + W, y,
                              fill="#8888bb", width=1)
            # Linee più spesse ogni 5 celle per orientamento
            for col in range(0, self.mappa_w + 1, 5):
                x = ox + col * cp
                c.create_line(x, oy, x, oy + H, fill="#aaaadd", width=2)
            for row in range(0, self.mappa_h + 1, 5):
                y = oy + row * cp
                c.create_line(ox, y, ox + W, y, fill="#aaaadd", width=2)

        # Terreni difficili (semi-trasparente con stipple)
        for (col, row) in self.terreni_difficili:
            if 0 <= col < self.mappa_w and 0 <= row < self.mappa_h:
                c.create_rectangle(
                    ox + col * cp + 1, oy + row * cp + 1,
                    ox + (col + 1) * cp - 1, oy + (row + 1) * cp - 1,
                    fill="#c87000", outline="#ffaa00", width=1,
                    stipple="gray50")

        # Misure
        if self.mostra_misure:
            for col in range(self.mappa_w):
                m = round(col * METERS_CELL)
                c.create_text(ox + col * cp + cp // 2, max(oy - 10, 10),
                              text=f"{m}m", fill="#aaaacc", font=("Consolas", 7))
            for row in range(self.mappa_h):
                m = round(row * METERS_CELL)
                c.create_text(max(ox - 16, 10), oy + row * cp + cp // 2,
                              text=f"{m}m", fill="#aaaacc", font=("Consolas", 7))

        # Token
        self._token_imgs = {}
        for t in self.tokens:
            self._disegna_token(t)

        # Highlight turno
        if self.fase == FASE_BATTAGLIA:
            self._evidenzia_turno()

        self._aggiorna_lista()
        self._aggiorna_label_turno()

    def _sfondo_default(self, c, cp, ox, oy):
        for row in range(self.mappa_h):
            for col in range(self.mappa_w):
                shade = "#222135" if (row + col) % 2 == 0 else "#1e1d30"
                c.create_rectangle(ox + col * cp, oy + row * cp,
                                   ox + (col + 1) * cp, oy + (row + 1) * cp,
                                   fill=shade, outline="")

    def _disegna_range(self, c, cp, ox, oy):
        """Celle raggiungibili. Se il token ha salto attivo, evidenzia tutta la mappa in ciano.
        Se è attiva una spinta, evidenzia le celle adiacenti al token spinto in azzurro."""
        # ── Modalità spinta: celle adiacenti al token spinto ─────────────────
        if self._spinta_token is not None:
            t = self._spinta_token
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    if dx == 0 and dy == 0:
                        continue
                    nx, ny = t.grid_x + dx, t.grid_y + dy
                    if 0 <= nx < self.mappa_w and 0 <= ny < self.mappa_h:
                        c.create_rectangle(
                            ox + nx * cp + 1, oy + ny * cp + 1,
                            ox + (nx + 1) * cp - 1, oy + (ny + 1) * cp - 1,
                            fill="", outline="#00ccff", width=2)
            return

        ordine = self._ordine()
        if not ordine: return
        t   = ordine[self.turno_idx % len(ordine)]

        # ── Salto attivo: tutta la mappa e' raggiungibile ────────────────────
        if t.salto_attivo:
            start = (t.grid_x, t.grid_y)
            for row in range(self.mappa_h):
                for col in range(self.mappa_w):
                    if (col, row) == start:
                        continue
                    c.create_rectangle(
                        ox + col * cp + 1, oy + row * cp + 1,
                        ox + (col + 1) * cp - 1, oy + (row + 1) * cp - 1,
                        fill="", outline="#00eeff", width=2)
            return

        rm  = t.metri_rimasti
        if rm <= 0: return

        # BFS dalla posizione attuale con i metri rimasti
        start = (t.grid_x, t.grid_y)
        dist  = {start: rm}
        queue = list([start])
        while queue:
            (cx2, cy2) = queue.pop(0)
            curr_rim = dist[(cx2, cy2)]
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    if dx == 0 and dy == 0:
                        continue
                    nx, ny = cx2 + dx, cy2 + dy
                    if not (0 <= nx < self.mappa_w and 0 <= ny < self.mappa_h):
                        continue
                    costo = METERS_CELL
                    if (nx, ny) in self.terreni_difficili and not t.ignora_terreno_difficile:
                        costo *= 2
                    nuovo_rim = curr_rim - costo
                    if nuovo_rim < 0:
                        continue
                    if (nx, ny) not in dist or dist[(nx, ny)] < nuovo_rim:
                        dist[(nx, ny)] = nuovo_rim
                        queue.append((nx, ny))

        for (col, row) in dist:
            if (col, row) == start:
                continue
            c.create_rectangle(
                ox + col * cp + 1, oy + row * cp + 1,
                ox + (col + 1) * cp - 1, oy + (row + 1) * cp - 1,
                fill="", outline="#2ecc71", width=2)

    def _disegna_token(self, t):
        c   = self.canvas
        cp  = self.cell_px
        ox  = self._offset_x
        oy  = self._offset_y
        dim = cp * t.size
        px  = ox + t.grid_x * cp
        py  = oy + t.grid_y * cp
        pad = 3

        for cid in t._canvas_ids:
            c.delete(cid)
        t._canvas_ids = []

        border = {"giocatore": BLUE, "mostro": RED, "npc": ORANGE}.get(t.tipo, BLUE)
        if self._selected and self._selected.id == t.id:
            border = GOLD

        oid = c.create_oval(px + pad, py + pad,
                             px + dim - pad, py + dim - pad,
                             fill=t.colore, outline=border, width=3,
                             tags=("token", f"tok_{t.id}"))
        t._canvas_ids.append(oid)

        # Immagine circolare
        if t.img_path and os.path.exists(t.img_path):
            try:
                sz  = dim - pad * 2
                img = Image.open(t.img_path).convert("RGBA").resize((sz, sz), Image.LANCZOS)
                mask = Image.new("L", (sz, sz), 0)
                ImageDraw.Draw(mask).ellipse((0, 0, sz - 1, sz - 1), fill=255)
                img.putalpha(mask)
                tk_img = ImageTk.PhotoImage(img)
                self._token_imgs[t.id] = tk_img
                iid = c.create_image(px + pad, py + pad, anchor="nw",
                                      image=tk_img,
                                      tags=("token", f"tok_{t.id}"))
                t._canvas_ids.append(iid)
            except Exception:
                pass

        # Nome sotto il token
        nid = c.create_text(px + dim // 2, py + dim + 9,
                              text=t.nome,
                              fill=TESTO, font=("Georgia", 8, "bold"),
                              tags=("token", f"tok_{t.id}"))
        t._canvas_ids.append(nid)

        # Movimento sopra il token
        if self.fase == FASE_BATTAGLIA:
            rm      = t.metri_rimasti
            modo_sym = {"terra": "", "volo": "🦅", "scavo": "⛏"}.get(t.modalita_movimento, "")
            if t.velocita_azzerata:
                col_mov = RED
                label   = f"BLOCCATO / {t.velocita_attiva:.0f} m"
            else:
                col_mov = GREEN if rm >= t.velocita_attiva * 0.5 else (ORANGE if rm > 0 else RED)
                label   = f"{modo_sym}{rm:.1f} / {t.velocita_attiva:.0f} m"
        else:
            col_mov = TESTO_DIM
            # In setup mostra tutte le velocità disponibili
            parts = [f"{t.velocita:.0f}m"]
            if t.velocita_volo > 0:
                parts.append(f"🦅{t.velocita_volo:.0f}")
            if t.velocita_scavo > 0:
                parts.append(f"⛏{t.velocita_scavo:.0f}")
            label = " ".join(parts)

        mid = c.create_text(px + dim // 2, py - 10,
                             text=label, fill=col_mov,
                             font=("Consolas", 7, "bold"),
                             tags=("token", f"tok_{t.id}"))
        t._canvas_ids.append(mid)

        # Icone flag (velocita azzerata / salto attivo)
        if self.fase == FASE_BATTAGLIA:
            flags = []
            if t.velocita_azzerata:
                flags.append(("STOP", RED))
            if t.salto_attivo:
                flags.append(("SALTO", "#00eeff"))
            for fi, (ftxt, fcol) in enumerate(flags):
                fid = c.create_text(px + dim // 2, py - 22 - fi * 11,
                                    text=ftxt, fill=fcol,
                                    font=("Consolas", 7, "bold"),
                                    tags=("token", f"tok_{t.id}"))
                t._canvas_ids.append(fid)

    def _evidenzia_turno(self):
        ordine = self._ordine()
        if not ordine: return
        t   = ordine[self.turno_idx % len(ordine)]
        cp  = self.cell_px
        ox  = self._offset_x
        oy  = self._offset_y
        px  = ox + t.grid_x * cp
        py  = oy + t.grid_y * cp
        dim = cp * t.size
        gid = self.canvas.create_oval(px - 5, py - 5,
                                       px + dim + 5, py + dim + 5,
                                       outline=GOLD, width=3, dash=(6, 3))
        self.canvas.tag_lower(gid)

    # ══════════════════════════════════════════════════════════════════════════
    # Lista e label turno
    # ══════════════════════════════════════════════════════════════════════════
    def _aggiorna_lista(self):
        for w in self.fr_lista.winfo_children():
            w.destroy()

        ordine = self._ordine()
        idx_c  = self.turno_idx % len(ordine) if ordine else -1

        for i, t in enumerate(ordine):
            corrente = (i == idx_c) and (self.fase == FASE_BATTAGLIA)
            bg_row   = GOLD if corrente else CARD2
            fg_row   = "#1a1a2e" if corrente else TESTO

            row = tk.Frame(self.fr_lista, bg=bg_row, pady=3)
            row.pack(fill="x", pady=1, padx=2)

            sym     = {"giocatore": "★", "mostro": "☠", "npc": "●"}.get(t.tipo, "?")
            col_sym = {"giocatore": BLUE, "mostro": RED, "npc": ORANGE}.get(t.tipo, BLUE)
            tk.Label(row, text=sym, bg=bg_row,
                     fg=col_sym if not corrente else "#1a1a2e",
                     font=("Arial", 11, "bold"), width=2).pack(side="left")

            tk.Label(row, text=t.nome,
                     font=("Georgia", 10, "bold"),
                     bg=bg_row, fg=fg_row, anchor="w", width=9).pack(side="left")

            tk.Label(row, text=f"ini:{t.iniziativa}",
                     font=("Consolas", 8), bg=bg_row,
                     fg=fg_row if corrente else TESTO_DIM).pack(side="left", padx=2)

            # Movimento
            if self.fase == FASE_BATTAGLIA:
                rm      = t.metri_rimasti
                col_mov = GREEN if rm >= t.velocita_attiva * 0.5 else (ORANGE if rm > 0 else RED)
                modo_sym = {"terra": "", "volo": "🦅", "scavo": "⛏"}.get(t.modalita_movimento, "")
                tk.Label(row, text=f"{modo_sym}{rm:.1f}/{t.velocita_attiva:.0f}m",
                         font=("Consolas", 9, "bold"), bg=bg_row,
                         fg=col_mov if not corrente else "#1a1a2e").pack(side="left", padx=3)
            else:
                parts = [f"{t.velocita:.0f}m"]
                if t.velocita_volo > 0:
                    parts.append(f"🦅{t.velocita_volo:.0f}")
                if t.velocita_scavo > 0:
                    parts.append(f"⛏{t.velocita_scavo:.0f}")
                tk.Label(row, text=" ".join(parts),
                         font=("Consolas", 8), bg=bg_row,
                         fg=TESTO_DIM if not corrente else "#1a1a2e").pack(side="left", padx=3)

            tk.Button(row, text="✎",
                      command=lambda tok=t: self._modifica_token(tok),
                      font=("Arial", 9), bg=BTN if not corrente else CARD2,
                      fg=TESTO, relief="flat", padx=4, pady=0,
                      cursor="hand2").pack(side="right", padx=2)

    def _aggiorna_label_turno(self):
        self.lbl_round.config(text=f"Round {self.round_num}")
        ordine = self._ordine()
        if self.fase == FASE_BATTAGLIA and ordine:
            t       = ordine[self.turno_idx % len(ordine)]
            rm      = t.metri_rimasti
            col_mov = GREEN if rm >= t.velocita_attiva * 0.5 else (ORANGE if rm > 0 else RED)
            modo_sym = {"terra": "🦶", "volo": "🦅", "scavo": "⛏"}.get(t.modalita_movimento, "")
            self.lbl_turno.config(text=f"Turno di:  {t.nome}")
            self.lbl_mov.config(text=f"{modo_sym} Movimento rimasto: {rm:.1f} m", fg=col_mov)
        else:
            self.lbl_turno.config(
                text="— SETUP —" if self.fase == FASE_SETUP else "—")
            self.lbl_mov.config(text="")

    def _ordine(self):
        return sorted(self.tokens, key=lambda t: -t.iniziativa)

    # ══════════════════════════════════════════════════════════════════════════
    # Turni
    # ══════════════════════════════════════════════════════════════════════════
    def _turno_succ(self):
        if self.fase != FASE_BATTAGLIA: return
        ordine = self._ordine()
        if not ordine: return
        self.turno_idx = (self.turno_idx + 1) % len(ordine)
        if self.turno_idx == 0:
            self.round_num += 1
        ordine[self.turno_idx % len(ordine)].reset_movimento()
        self._turno_snapshot = None
        self._salva_stato()
        self._disegna_tutto()

    def _turno_prec(self):
        if self.fase != FASE_BATTAGLIA: return
        ordine = self._ordine()
        if not ordine: return
        if self.turno_idx == 0 and self.round_num > 1:
            self.round_num -= 1
        self.turno_idx = (self.turno_idx - 1) % len(ordine)
        self._turno_snapshot = None
        self._salva_stato()
        self._disegna_tutto()

    def _reset_turni(self):
        self.turno_idx = 0
        self.round_num = 1
        for t in self.tokens:
            t.reset_movimento()
        self._salva_stato()
        self._disegna_tutto()

    # ══════════════════════════════════════════════════════════════════════════
    # Token: crea / modifica / elimina
    # ══════════════════════════════════════════════════════════════════════════
    def _nuovo_token(self, tipo):
        dlg = TokenDialog(self.root, tipo=tipo)
        if dlg.result:
            self.tokens.append(Token(tipo=tipo, **dlg.result))
            self._salva_stato()
            self._disegna_tutto()

    def _modifica_token(self, token):
        dlg = TokenDialog(self.root, token=token)
        if dlg.result:
            for k, v in dlg.result.items():
                setattr(token, k, v)
            self._salva_stato()
            self._disegna_tutto()

    def _elimina_token(self, token):
        if messagebox.askyesno("Elimina", f"Rimuovere {token.nome}?", parent=self.root):
            self.tokens.remove(token)
            if self._selected and self._selected.id == token.id:
                self._selected = None
            self._salva_stato()
            self._disegna_tutto()

    # ══════════════════════════════════════════════════════════════════════════
    # Mouse
    # ══════════════════════════════════════════════════════════════════════════
    def _token_at(self, cx, cy):
        cp = self.cell_px
        ox = self._offset_x
        oy = self._offset_y
        for t in reversed(self.tokens):
            tx  = ox + t.grid_x * cp
            ty  = oy + t.grid_y * cp
            dim = cp * t.size
            if tx <= cx <= tx + dim and ty <= cy <= ty + dim:
                return t
        return None

    def _costo_percorso(self, sx, sy, ex, ey, ignora_terreno=False):
        """Costo minimo in metri da (sx,sy) a (ex,ey) con Dijkstra, diagonali a 1.5m,
           terreno difficile raddoppia il costo (ignorato da volo/scavo)."""
        import heapq
        start = (sx, sy)
        goal  = (ex, ey)
        if start == goal:
            return 0.0
        heap = [(0.0, start)]
        best = {start: 0.0}
        while heap:
            cost, (cx2, cy2) = heapq.heappop(heap)
            if (cx2, cy2) == goal:
                return cost
            if cost > best.get((cx2, cy2), float("inf")):
                continue
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    if dx == 0 and dy == 0:
                        continue
                    nx, ny = cx2 + dx, cy2 + dy
                    if not (0 <= nx < self.mappa_w and 0 <= ny < self.mappa_h):
                        continue
                    passo = METERS_CELL
                    if (nx, ny) in self.terreni_difficili and not ignora_terreno:
                        passo *= 2
                    nc = cost + passo
                    if nc < best.get((nx, ny), float("inf")):
                        best[(nx, ny)] = nc
                        heapq.heappush(heap, (nc, (nx, ny)))
        return None  # irraggiungibile

    def _on_click(self, e):
        # Spazio tenuto: pan universale, ignora tutto il resto
        if self._space_held:
            self._pan_start = (e.x, e.y)
            return

        if self._terreno_mode:
            self._toggle_cella_terreno(e)
            return

        t = self._token_at(e.x, e.y)

        if self.fase == FASE_BATTAGLIA:
            # ── MODALITÀ BATTAGLIA: click su token = seleziona
            #                       click su cella adiacente = muovi
            ordine = self._ordine()
            token_di_turno = ordine[self.turno_idx % len(ordine)] if ordine else None

            # Se il token di turno è già selezionato, il click va SEMPRE
            # interpretato come tentativo di movimento (anche se c'è un altro
            # token nella cella di destinazione: passare attraverso alleati/nemici
            # è legale in molti casi e comunque è l'intenzione del giocatore).
            if self._selected is not None and self._selected is token_di_turno:
                if t is token_di_turno:
                    # Ha cliccato di nuovo sul proprio token: deseleziona
                    self._selected   = None
                    self._drag_token = None
                    self._pan_start  = None
                    self._disegna_tutto()
                else:
                    # Cella con o senza un altro token → tenta il movimento
                    self._muovi_token_click(e)
            elif t:
                if token_di_turno and t is token_di_turno:
                    # Selezione del token di turno
                    self._selected   = t
                    self._drag_token = t
                    if self._turno_snapshot is None:
                        self._turno_snapshot = (t.grid_x, t.grid_y, t.metri_usati)
                else:
                    # Click su token non di turno: seleziona solo visivamente
                    self._selected   = t
                    self._drag_token = None
                self._pan_start = None
                self._disegna_tutto()
            else:
                self._drag_token = None
                self._pan_start  = (e.x, e.y)
                self._disegna_tutto()
        else:
            # ── MODALITA SETUP: drag classico ────────────────────────────────
            if t:
                self._drag_token      = t
                self._drag_start_grid = (t.grid_x, t.grid_y)
                self._drag_ox = e.x - (self._offset_x + t.grid_x * self.cell_px)
                self._drag_oy = e.y - (self._offset_y + t.grid_y * self.cell_px)
                self._selected  = t
                self._pan_start = None
            else:
                self._drag_token = None
                self._selected   = None
                self._pan_start  = (e.x, e.y)
                self._disegna_tutto()

    def _muovi_token_click(self, e):
        """In fase battaglia: sposta il token selezionato nella cella cliccata.
        - Normale: deve essere adiacente e avere metri rimasti sufficienti.
        - Salto attivo: qualsiasi cella valida, senza consumare movimento.
        - Velocita azzerata: nessun movimento consentito.
        """
        t = self._selected
        if t is None:
            return
        ordine = self._ordine()
        if not ordine or t is not ordine[self.turno_idx % len(ordine)]:
            return

        cp = self.cell_px
        ox = self._offset_x
        oy = self._offset_y

        # Cella cliccata
        col = int((e.x - ox) / cp)
        row = int((e.y - oy) / cp)

        # Deve essere dentro la mappa
        if not (0 <= col < self.mappa_w and 0 <= row < self.mappa_h):
            return

        # ── MODALITA SALTO ────────────────────────────────────────────────────
        if t.salto_attivo:
            # Cella interna al token → ignora
            if t.grid_x <= col <= t.grid_x + t.size - 1 and \
               t.grid_y <= row <= t.grid_y + t.size - 1:
                return
            # Nuova posizione: usiamo la cella cliccata come angolo in alto a sinistra
            # ma clamp per non uscire dalla mappa
            new_col = max(0, min(self.mappa_w - t.size, col))
            new_row = max(0, min(self.mappa_h - t.size, row))
            t.grid_x       = new_col
            t.grid_y       = new_row
            t.salto_attivo = False   # salto consumato
            self._salva_stato()
            self._disegna_tutto()
            return

        # ── MOVIMENTO NORMALE ─────────────────────────────────────────────────
        # Per token di size > 1, la cella "adiacente" va calcolata rispetto alla
        # faccia più vicina del token, non dall'angolo in alto a sinistra.
        # Il token occupa le celle [grid_x .. grid_x+size-1] × [grid_y .. grid_y+size-1].
        # Calcoliamo la distanza dalla faccia più vicina su ogni asse:
        #   se col è dentro il range x del token → dx_face = 0
        #   se col è a sinistra               → dx_face = col - grid_x  (< 0)
        #   se col è a destra (fuori)          → dx_face = col - (grid_x + size - 1)  (> 0)
        dx_face = 0
        if col < t.grid_x:
            dx_face = col - t.grid_x
        elif col > t.grid_x + t.size - 1:
            dx_face = col - (t.grid_x + t.size - 1)

        dy_face = 0
        if row < t.grid_y:
            dy_face = row - t.grid_y
        elif row > t.grid_y + t.size - 1:
            dy_face = row - (t.grid_y + t.size - 1)

        if abs(dx_face) > 1 or abs(dy_face) > 1 or (dx_face == 0 and dy_face == 0):
            return  # non adiacente (o cella interna al token)

        # Direzione del passo (1 cella) → nuova posizione dell'angolo in alto a sinistra
        # Muoviamo il token di (dx_face, dy_face) celle
        dx = dx_face
        dy = dy_face

        # Nuova posizione del token (angolo in alto a sinistra)
        new_col = t.grid_x + dx
        new_row = t.grid_y + dy

        # Deve stare dentro la mappa con tutto il corpo
        if not (0 <= new_col and new_col + t.size - 1 < self.mappa_w and
                0 <= new_row and new_row + t.size - 1 < self.mappa_h):
            return

        # Calcola costo del passo: terreno difficile sulla cella di destinazione principale
        # (cella "di fronte" al movimento, ovvero quella nuova che il bordo anteriore occuperà)
        passo = METERS_CELL
        # Controlla se una qualunque delle celle che il token andrà ad occupare è terreno difficile
        if not t.ignora_terreno_difficile:
            for cx in range(new_col, new_col + t.size):
                for cy in range(new_row, new_row + t.size):
                    if (cx, cy) in self.terreni_difficili:
                        passo = METERS_CELL * 2
                        break

        if t.metri_rimasti <= 0:
            return
        nuovo_usati = t.metri_usati + passo
        if nuovo_usati > t.velocita_attiva:
            return  # movimento insufficiente

        t.grid_x      = new_col
        t.grid_y      = new_row
        t.metri_usati = nuovo_usati
        self._salva_stato()
        self._disegna_tutto()

    def _on_drag(self, e):
        # Spazio tenuto: pan universale
        if self._space_held:
            if self._pan_start:
                self._offset_x += e.x - self._pan_start[0]
                self._offset_y += e.y - self._pan_start[1]
                self._pan_start = (e.x, e.y)
                self._pan_request()
            return

        # In modalita terreno: pittura tenendo premuto il tasto
        if self._terreno_mode:
            self._pinta_terreno(e)
            return

        if self.fase == FASE_BATTAGLIA:
            # In battaglia non si trascina: solo pan
            if self._pan_start:
                self._offset_x += e.x - self._pan_start[0]
                self._offset_y += e.y - self._pan_start[1]
                self._pan_start = (e.x, e.y)
                self._pan_request()

        # Setup: drag classico
        if self._drag_token:
            t  = self._drag_token
            cp = self.cell_px
            ox = self._offset_x
            oy = self._offset_y

            new_x = max(0, min(self.mappa_w - t.size,
                               round((e.x - self._drag_ox - ox) / cp)))
            new_y = max(0, min(self.mappa_h - t.size,
                               round((e.y - self._drag_oy - oy) / cp)))
            t.grid_x = new_x
            t.grid_y = new_y
            self._disegna_tutto()

        elif self._pan_start:
            self._offset_x += e.x - self._pan_start[0]
            self._offset_y += e.y - self._pan_start[1]
            self._pan_start = (e.x, e.y)

    def _on_release(self, e):
        if self._drag_token and self.fase == FASE_SETUP:
            self._salva_stato()
        self._drag_token = None
        self._pan_start  = None

    def _on_right_click(self, e):
        t = self._token_at(e.x, e.y)
        if not t: return
        menu = tk.Menu(self.root, tearoff=0, bg=CARD, fg=TESTO,
                       activebackground=BTN_HOV, activeforeground=TESTO,
                       font=("Georgia", 10))
        menu.add_command(label=f"✎  Modifica  {t.nome}",
                         command=lambda: self._modifica_token(t))
        menu.add_separator()
        menu.add_command(label=f"½  Dimezza velocità  ({t.velocita:.0f}→{t.velocita/2:.1f} m)",
                         command=lambda: self._scala_velocita(t, 0.5))
        menu.add_command(label=f"×2  Raddoppia velocità  ({t.velocita:.0f}→{t.velocita*2:.0f} m)",
                         command=lambda: self._scala_velocita(t, 2.0))

        # ── Selezione modalità di movimento (solo in battaglia) ──────────────
        if self.fase == FASE_BATTAGLIA:
            menu.add_separator()
            # Indicatori modalità attiva
            check = {m: ("✔  " if t.modalita_movimento == m else "     ")
                     for m in ("terra", "volo", "scavo")}

            menu.add_command(
                label=f"{check['terra']}🦶 Camminata  ({t.velocita:.0f} m)",
                command=lambda: self._imposta_modalita(t, "terra"))

            lbl_volo = (f"{check['volo']}🦅 Volo  ({t.velocita_volo:.0f} m)"
                        if t.velocita_volo > 0
                        else "     🦅 Volo  — non disponibile")
            menu.add_command(label=lbl_volo,
                             state="normal" if t.velocita_volo > 0 else "disabled",
                             command=lambda: self._imposta_modalita(t, "volo"))

            lbl_scavo = (f"{check['scavo']}⛏ Scavo  ({t.velocita_scavo:.0f} m)"
                         if t.velocita_scavo > 0
                         else "     ⛏ Scavo  — non disponibile")
            menu.add_command(label=lbl_scavo,
                             state="normal" if t.velocita_scavo > 0 else "disabled",
                             command=lambda: self._imposta_modalita(t, "scavo"))

        menu.add_separator()
        # ── Velocità azzerata (flag toggle) ──────────────────────────────────
        if t.velocita_azzerata:
            lbl_freeze = "🔓  Ripristina velocità  [flag attivo]"
        else:
            lbl_freeze = f"🔒  Azzera velocità  ({t.velocita:.0f} → 0 m)"
        menu.add_command(label=lbl_freeze,
                         command=lambda: self._toggle_velocita_azzerata(t))
        # ── Salto ─────────────────────────────────────────────────────────────
        if t.salto_attivo:
            lbl_salto = "↕  Annulla Salto  [in attesa]"
        else:
            lbl_salto = "↕  Salto  (prossima cella gratis, nessun vincolo)"
        menu.add_command(label=lbl_salto,
                         command=lambda: self._toggle_salto(t))
        if self.fase == FASE_BATTAGLIA:
            menu.add_separator()
            menu.add_command(label="↺  Reset movimento turno",
                             command=lambda: self._reset_mov_token(t))
            menu.add_separator()
            menu.add_command(label="💨  Spingi  (sposta fuori turno)",
                             command=lambda: self._avvia_spinta(t))
        menu.add_separator()
        menu.add_command(label="☠  Elimina",
                         command=lambda: self._elimina_token(t))
        menu.post(e.x_root, e.y_root)

    def _scala_velocita(self, t, fattore):
        t.velocita = max(1.5, t.velocita * fattore)
        # Aggiorna anche metri_usati se necessario
        if t.metri_usati > t.velocita:
            t.metri_usati = t.velocita
        self._salva_stato()
        self._disegna_tutto()

    def _imposta_modalita(self, t, modalita):
        """Cambia la modalità di movimento del token e resetta i metri usati."""
        if t.modalita_movimento != modalita:
            t.modalita_movimento = modalita
            t.metri_usati = 0.0   # il cambio modalità azzera il movimento usato
        self._salva_stato()
        self._disegna_tutto()

    def _reset_mov_token(self, t):
        t.reset_movimento()
        self._turno_snapshot = None
        self._salva_stato()
        self._disegna_tutto()


    def _toggle_velocita_azzerata(self, t):
        """Attiva/disattiva il blocco velocita a 0 per questo token."""
        t.velocita_azzerata = not t.velocita_azzerata
        self._salva_stato()
        self._disegna_tutto()

    def _toggle_salto(self, t):
        """Attiva/disattiva la modalita salto: il prossimo click sposta il token
        su qualsiasi cella valida senza scalare i metri rimasti."""
        t.salto_attivo = not t.salto_attivo
        if t.salto_attivo:
            for other in self.tokens:
                if other is not t:
                    other.salto_attivo = False
            if self.fase == FASE_BATTAGLIA:
                self._selected = t
        self._disegna_tutto()

    # ── Spinta (movimento fuori turno) ────────────────────────────────────────
    def _avvia_spinta(self, token):
        """Entra in modalità spinta: il prossimo click su una cella adiacente
        sposta il token anche se non è il suo turno (es. effetto spinta magica,
        scivolamento, collisione). Non consuma il movimento del turno corrente."""
        # Annulla eventuali spinte precedenti
        self._spinta_token = token
        self._selected = token
        self.canvas.config(cursor="exchange")
        # Bind temporaneo: cattura il prossimo click sinistro sul canvas
        self._spinta_bind_id = self.canvas.bind("<ButtonPress-1>", self._on_click_spinta, add=False)
        # Avvisa visivamente
        self._disegna_tutto()
        # Mostra banner temporaneo
        if not hasattr(self, "_lbl_spinta") or not self._lbl_spinta:
            self._lbl_spinta = tk.Label(
                self.root,
                font=("Georgia", 10, "bold"), bg="#003366", fg="#00ccff",
                padx=8, pady=4, relief="flat")
            self._lbl_spinta.place(relx=0.5, rely=0.97, anchor="s")
        self._lbl_spinta.config(
            text=f"💨  SPINTA: clicca la cella di destinazione per {token.nome}   [Esc per annullare]")
        self.root.bind("<Escape>", self._annulla_spinta)

    def _on_click_spinta(self, e):
        """Gestisce il click durante la modalità spinta."""
        t = self._spinta_token   # salva PRIMA di annullare
        self._annulla_spinta()   # ripristina cursore/binding
        if t is None:
            return
        cp = self.cell_px
        ox = self._offset_x
        oy = self._offset_y
        col = int((e.x - ox) / cp)
        row = int((e.y - oy) / cp)
        if not (0 <= col < self.mappa_w and 0 <= row < self.mappa_h):
            return

        # Adiacenza rispetto alla faccia più vicina (uguale a _muovi_token_click)
        dx_face = 0
        if col < t.grid_x:
            dx_face = col - t.grid_x
        elif col > t.grid_x + t.size - 1:
            dx_face = col - (t.grid_x + t.size - 1)

        dy_face = 0
        if row < t.grid_y:
            dy_face = row - t.grid_y
        elif row > t.grid_y + t.size - 1:
            dy_face = row - (t.grid_y + t.size - 1)

        if abs(dx_face) > 1 or abs(dy_face) > 1 or (dx_face == 0 and dy_face == 0):
            messagebox.showinfo(
                "Spinta", "Puoi spingere il token solo in una cella adiacente (max 1 passo).",
                parent=self.root)
            return

        new_col = t.grid_x + dx_face
        new_row = t.grid_y + dy_face
        # Clamp dentro la mappa
        new_col = max(0, min(self.mappa_w - t.size, new_col))
        new_row = max(0, min(self.mappa_h - t.size, new_row))
        t.grid_x = new_col
        t.grid_y = new_row
        self._salva_stato()
        self._disegna_tutto()

    def _annulla_spinta(self, event=None):
        """Ripristina lo stato normale dopo una spinta (completata o annullata)."""
        self._spinta_token = None
        self._selected     = None
        self.canvas.config(cursor="crosshair")
        # Ripristina il binding originale del click sinistro
        self.canvas.bind("<ButtonPress-1>", self._on_click)
        self.root.unbind("<Escape>")
        if hasattr(self, "_lbl_spinta") and self._lbl_spinta:
            self._lbl_spinta.destroy()
            self._lbl_spinta = None
        self._disegna_tutto()

    # ── Terreno difficile ─────────────────────────────────────────────────────
    def _toggle_terreno_mode(self):
        self._terreno_mode = not self._terreno_mode
        if self._terreno_mode:
            self._btn_terreno.config(bg="#7a4a00", fg=GOLD)
            self.lbl_terreno_mode.config(
                text="MODALITÀ TERRENO: click/trascina per aggiungere/rimuovere celle")
            self.canvas.config(cursor="pencil")
        else:
            self._btn_terreno.config(bg=BTN, fg=TESTO)
            self.lbl_terreno_mode.config(text="")
            self.canvas.config(cursor="crosshair")

    def _toggle_cella_terreno(self, e):
        """Click singolo: aggiunge o rimuove la cella."""
        cp = self.cell_px
        col = int((e.x - self._offset_x) / cp)
        row = int((e.y - self._offset_y) / cp)
        if not (0 <= col < self.mappa_w and 0 <= row < self.mappa_h):
            return
        cell = (col, row)
        # Determina al click se stiamo aggiungendo o rimuovendo,
        # e mantieni quella modalità per tutto il drag successivo
        if cell in self.terreni_difficili:
            self.terreni_difficili.discard(cell)
            self._terreno_paint_mode = "rimuovi"
        else:
            self.terreni_difficili.add(cell)
            self._terreno_paint_mode = "aggiungi"
        self._salva_stato()
        self._disegna_tutto()

    def _pinta_terreno(self, e):
        """Drag con tasto premuto: continua ad aggiungere/rimuovere."""
        cp = self.cell_px
        col = int((e.x - self._offset_x) / cp)
        row = int((e.y - self._offset_y) / cp)
        if not (0 <= col < self.mappa_w and 0 <= row < self.mappa_h):
            return
        cell = (col, row)
        mode = getattr(self, "_terreno_paint_mode", "aggiungi")
        if mode == "aggiungi" and cell not in self.terreni_difficili:
            self.terreni_difficili.add(cell)
            self._salva_stato()
            self._disegna_tutto()
        elif mode == "rimuovi" and cell in self.terreni_difficili:
            self.terreni_difficili.discard(cell)
            self._salva_stato()
            self._disegna_tutto()

    def _cancella_terreno(self):
        if messagebox.askyesno("Terreno", "Cancellare tutto il terreno difficile?",
                               parent=self.root):
            self.terreni_difficili.clear()
            self._salva_stato()
            self._disegna_tutto()

    # ── Ctrl+Z ────────────────────────────────────────────────────────────────
    def _ctrl_z(self, event=None):
        if self.fase != FASE_BATTAGLIA:
            return
        ordine = self._ordine()
        if not ordine:
            return
        t = ordine[self.turno_idx % len(ordine)]
        # Riporta il token alla posizione di inizio turno
        t.grid_x = t._start_grid[0]
        t.grid_y = t._start_grid[1]
        t.metri_usati = 0.0
        self._turno_snapshot = None
        self._drag_token = None
        self._salva_stato()
        self._disegna_tutto()

    def _pan_middle_press(self, e):
        self._pan_start = (e.x, e.y)

    def _space_press(self, event=None):
        if not self._space_held:
            self._space_held = True
            self.canvas.config(cursor="fleur")

    def _space_release(self, event=None):
        self._space_held = False
        self._pan_start  = None
        self.canvas.config(cursor="crosshair")

    def _pan_move(self, e):
        if self._pan_start:
            self._offset_x  += e.x - self._pan_start[0]
            self._offset_y  += e.y - self._pan_start[1]
            self._pan_start  = (e.x, e.y)
            self._pan_request()

    def _pan_request(self):
        """Chiede un ridisegno; se uno e' gia' in coda non ne accoda un altro (throttle 16ms)."""
        if not self._pan_pending:
            self._pan_pending = True
            self.root.after(16, self._pan_flush)

    def _pan_flush(self):
        self._pan_pending = False
        self._disegna_tutto()

    def _on_wheel(self, e):
        if e.num == 4 or (hasattr(e, "delta") and e.delta > 0):
            self.cell_px = min(MAX_CELL, self.cell_px + 4)
        else:
            self.cell_px = max(MIN_CELL, self.cell_px - 4)
        self.zoom_var.set(self.cell_px)
        self._disegna_tutto()

    def _apri_iniziativa(self):
        """Apre il tracker iniziativa come finestra separata (una sola istanza)."""
        if hasattr(self, "_win_iniziativa") and self._win_iniziativa and \
                self._win_iniziativa.winfo_exists():
            self._win_iniziativa.lift()
            return
        self._win_iniziativa = InizativaWindow(self.root, app=self)


# ─── Tracker Iniziativa (finestra separata) ───────────────────────────────────
INIT_SAVE = os.path.join(SCRIPT_DIR, "iniziativa_salvataggio.json")
DEFAULT_NOMI_INIT = [f"Giocatore {i+1}" for i in range(8)]

def _carica_init():
    if os.path.exists(INIT_SAVE):
        try:
            with open(INIT_SAVE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {"nomi": list(DEFAULT_NOMI_INIT),
            "modificatori": [0]*8, "selezionati": [False]*8,
            "numero_mostri": 0, "mostri": []}

def _salva_init(dati):
    try:
        with open(INIT_SAVE, "w", encoding="utf-8") as f:
            json.dump(dati, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"Errore salvataggio iniziativa: {e}")

import random as _random

class InizativaWindow(tk.Toplevel):
    def __init__(self, parent, app=None):
        super().__init__(parent)
        self.title("🎲 Tracker Iniziativa D&D")
        self.configure(bg=BG)
        self.geometry("960x660")
        self.resizable(True, True)
        self.protocol("WM_DELETE_WINDOW", self._chiudi)

        self._app = app  # riferimento all'istanza App (battaglia)

        self.dati = _carica_init()
        # Assicura 8 slot
        for lst in ("nomi", "modificatori", "selezionati"):
            while len(self.dati[lst]) < 8:
                self.dati[lst].append(DEFAULT_NOMI_INIT[len(self.dati[lst])]
                                      if lst == "nomi"
                                      else (0 if lst == "modificatori" else False))
        self.mostri_personalizzati = self.dati.get("mostri", [])

        # ── Sincronizzazione con battaglia ────────────────────────────────────
        # Sovrascrive nomi/selezioni con i token presenti in battaglia
        self._sincronizza_da_battaglia()

        self._build()
        self._carica_stato_ui()

    def _sincronizza_da_battaglia(self):
        """Legge i token dalla battaglia e aggiorna giocatori/NPC e mostri nel tracker."""
        if not self._app:
            return
        tokens = self._app.tokens

        giocatori_npc = [t for t in tokens if t.tipo in ("giocatore", "npc")]
        mostri        = [t for t in tokens if t.tipo == "mostro"]

        # ── Aggiorna slot giocatori/NPC ──────────────────────────────────────
        if giocatori_npc:
            # Espande le liste se servono più slot
            while len(self.dati["nomi"]) < len(giocatori_npc):
                self.dati["nomi"].append(f"Giocatore {len(self.dati['nomi'])+1}")
                self.dati["modificatori"].append(0)
                self.dati["selezionati"].append(False)

            for i, t in enumerate(giocatori_npc):
                self.dati["nomi"][i]       = t.nome
                self.dati["selezionati"][i] = True
                # Mantieni il modificatore già impostato

            # Deseleziona slot oltre il numero di token
            for i in range(len(giocatori_npc), len(self.dati["nomi"])):
                self.dati["selezionati"][i] = False

        # ── Aggiorna mostri ──────────────────────────────────────────────────
        if mostri:
            self.dati["numero_mostri"] = len(mostri)
            # Ricostruisce la lista mostri dal nome dei token
            self.mostri_personalizzati = []
            for t in mostri:
                self.mostri_personalizzati.append({"nome": t.nome, "mod": 0})
            self.dati["mostri"] = list(self.mostri_personalizzati)

    def _build(self):
        hdr = tk.Frame(self, bg=CARD, pady=10)
        hdr.pack(fill="x")
        tk.Label(hdr, text="⚔  TRACKER INIZIATIVA  ⚔",
                 font=("Georgia", 17, "bold"), bg=CARD, fg=GOLD).pack()
        tk.Label(hdr, text="Dungeons & Dragons",
                 font=("Georgia", 10, "italic"), bg=CARD, fg=TESTO_DIM).pack()

        # Avviso sincronizzazione
        if self._app and self._app.tokens:
            tk.Label(self, text="⟳  Sincronizzato con il campo di battaglia",
                     font=("Georgia", 8, "italic"), bg=BG, fg=TESTO_DIM).pack(pady=(2,0))

        corpo = tk.Frame(self, bg=BG)
        corpo.pack(fill="both", expand=True, padx=14, pady=10)
        col_sx = tk.Frame(corpo, bg=BG)
        col_sx.pack(side="left", fill="both", expand=True, padx=(0,7))
        col_dx = tk.Frame(corpo, bg=BG)
        col_dx.pack(side="right", fill="both", expand=True, padx=(7,0))

        # ── Giocatori
        self._card_label(col_sx, "GIOCATORI / NPC")
        self.frame_giocatori = tk.Frame(col_sx, bg=CARD)
        self.frame_giocatori.pack(fill="x", pady=(0,6))
        self._build_giocatori()
        self._btn(col_sx, "+ Aggiungi giocatore",
                  self._aggiungi_giocatore, fg=TESTO_DIM).pack(fill="x", pady=(0,10))

        # ── Mostri
        self._card_label(col_sx, "MOSTRI")
        card_m = tk.Frame(col_sx, bg=CARD)
        card_m.pack(fill="x", pady=(0,6))
        self.numero_mostri = tk.IntVar(value=self.dati.get("numero_mostri", 0))
        cnt = tk.Frame(card_m, bg=CARD); cnt.pack(pady=8)
        self._btn(cnt, "➖", self._dim_mostri, w=3).pack(side="left", padx=4)
        tk.Label(cnt, textvariable=self.numero_mostri,
                 font=("Courier New", 20, "bold"), bg=CARD, fg=TESTO, width=3).pack(side="left")
        self._btn(cnt, "➕", self._aum_mostri, w=3).pack(side="left", padx=4)
        self._btn(cnt, "⚙", self._modifica_mostri, w=3).pack(side="left", padx=10)

        self._btn(col_sx, "🎲  TIRA INIZIATIVA",
                  self._tira, big=True).pack(fill="x", pady=6)
        self._btn(col_sx, "↺  Azzera risultati",
                  self._azzera, fg=TESTO_DIM).pack(fill="x")

        # ── Risultati
        self._card_label(col_dx, "ORDINE DI INIZIATIVA")
        info = tk.Label(col_dx,
                        text="Il risultato aggiorna automaticamente l'ordine in battaglia",
                        font=("Georgia", 8, "italic"), bg=BG, fg=TESTO_DIM, wraplength=300)
        info.pack(anchor="w", pady=(0,4))
        frame_ris = tk.Frame(col_dx, bg=CARD)
        frame_ris.pack(fill="both", expand=True)
        self.lista = tk.Listbox(frame_ris, bg="#0e0d1a", fg=TESTO,
                                font=("Consolas", 14), selectbackground=CARD2,
                                borderwidth=0, highlightthickness=0, activestyle="none")
        self.lista.pack(fill="both", expand=True, padx=10, pady=10)
        sb = tk.Scrollbar(frame_ris, command=self.lista.yview, bg=CARD2)
        self.lista.config(yscrollcommand=sb.set)

    def _build_giocatori(self):
        for w in self.frame_giocatori.winfo_children():
            w.destroy()
        self.checkbox_vars = []
        self.nome_vars     = []
        self.mod_entries   = []
        for i, nome in enumerate(self.dati["nomi"]):
            self._riga_giocatore(i, nome)

    def _riga_giocatore(self, i, nome):
        riga = tk.Frame(self.frame_giocatori, bg=CARD)
        riga.pack(fill="x", pady=2, padx=8)
        var = tk.BooleanVar(value=self.dati["selezionati"][i] if i < len(self.dati["selezionati"]) else False)
        cb = tk.Checkbutton(riga, variable=var, bg=BTN, activebackground=BTN_HOV,
                            selectcolor=CARD2, indicatoron=0, padx=8, pady=6,
                            relief="flat", bd=0, text="✓", fg=ACCENT,
                            font=("Arial", 12, "bold"), width=2,
                            command=self._salva_stato_ui)
        cb.pack(side="left", padx=(0,6))
        self.checkbox_vars.append(var)
        nome_var = tk.StringVar(value=nome)
        self.nome_vars.append(nome_var)
        lbl_nome = tk.Label(riga, textvariable=nome_var,
                            font=("Georgia", 13, "bold"), bg=BTN, fg=TESTO,
                            anchor="w", width=14, padx=8, pady=5, cursor="hand2")
        lbl_nome.pack(side="left")
        lbl_nome.bind("<Button-1>", lambda e, idx=i: self._rinomina(idx))
        lbl_nome.bind("<Enter>", lambda e, w=lbl_nome: w.config(bg=BTN_HOV))
        lbl_nome.bind("<Leave>", lambda e, w=lbl_nome: w.config(bg=BTN))
        tk.Label(riga, text="MOD", font=("Georgia", 9),
                 bg=CARD, fg=TESTO_DIM).pack(side="left", padx=(8,2))
        mod_val = self.dati["modificatori"][i] if i < len(self.dati["modificatori"]) else 0
        ent = tk.Entry(riga, width=4, justify="center", font=("Consolas", 13),
                       bg=CARD2, fg=TESTO, insertbackground=TESTO,
                       relief="flat", highlightthickness=1,
                       highlightbackground=TESTO_DIM, highlightcolor=ACCENT)
        ent.insert(0, str(mod_val))
        ent.pack(side="left", padx=4)
        ent.bind("<FocusOut>", lambda e: self._salva_stato_ui())
        self.mod_entries.append(ent)
        btn_del = tk.Button(riga, text="✕", command=lambda idx=i: self._rimuovi_giocatore(idx),
                            bg=BTN, fg=RED, font=("Arial", 10, "bold"),
                            relief="flat", padx=6, cursor="hand2")
        btn_del.pack(side="right", padx=2)

    def _rinomina(self, i):
        from tkinter import simpledialog
        nuovo = simpledialog.askstring("Rinomina", "Nuovo nome:",
                                       initialvalue=self.dati["nomi"][i], parent=self)
        if nuovo and nuovo.strip():
            self.dati["nomi"][i] = nuovo.strip()
            self.nome_vars[i].set(nuovo.strip())
            self._salva_stato_ui()

    def _aggiungi_giocatore(self):
        from tkinter import simpledialog
        nuovo = simpledialog.askstring("Nuovo giocatore", "Nome del giocatore:", parent=self)
        if nuovo and nuovo.strip():
            self.dati["nomi"].append(nuovo.strip())
            self.dati["modificatori"].append(0)
            self.dati["selezionati"].append(False)
            self._build_giocatori()
            self._salva_stato_ui()

    def _rimuovi_giocatore(self, i):
        if len(self.dati["nomi"]) <= 1:
            messagebox.showinfo("Attenzione", "Devi avere almeno un giocatore.", parent=self)
            return
        self.dati["nomi"].pop(i)
        self.dati["modificatori"].pop(i)
        self.dati["selezionati"].pop(i)
        self._build_giocatori()
        self._salva_stato_ui()

    def _aum_mostri(self):
        self.numero_mostri.set(self.numero_mostri.get() + 1)
        self._salva_stato_ui()

    def _dim_mostri(self):
        if self.numero_mostri.get() > 0:
            self.numero_mostri.set(self.numero_mostri.get() - 1)
            self._salva_stato_ui()

    def _modifica_mostri(self):
        n = self.numero_mostri.get()
        while len(self.mostri_personalizzati) < n:
            self.mostri_personalizzati.append(
                {"nome": f"Mostro {len(self.mostri_personalizzati)+1}", "mod": 0})
        while len(self.mostri_personalizzati) > n:
            self.mostri_personalizzati.pop()
        top = tk.Toplevel(self)
        top.title("Modifica Mostri")
        top.configure(bg=BG)
        top.geometry("420x420")
        top.resizable(False, True)
        tk.Label(top, text="⚔  MOSTRI", font=("Georgia", 14, "bold"),
                 bg=BG, fg=GOLD).pack(pady=(12,6))
        tk.Label(top, text="clicca sul nome per modificarlo  |  colonna destra = MOD",
                 font=("Georgia", 9, "italic"), bg=BG, fg=TESTO_DIM).pack()
        frame_lista = tk.Frame(top, bg=BG)
        frame_lista.pack(fill="both", expand=True, padx=14, pady=8)
        nome_vars_m = []
        mod_entries_m = []
        for i, m in enumerate(self.mostri_personalizzati):
            riga = tk.Frame(frame_lista, bg=CARD); riga.pack(fill="x", pady=2)
            nv = tk.StringVar(value=m["nome"]); nome_vars_m.append(nv)
            lbl = tk.Label(riga, textvariable=nv, font=("Georgia", 12, "bold"),
                           bg=BTN, fg=TESTO, anchor="w", width=16, padx=8, pady=5, cursor="hand2")
            lbl.pack(side="left")
            def rinomina_mostro(e, idx=i, nv=nv):
                from tkinter import simpledialog
                nuovo = simpledialog.askstring("Rinomina", "Nuovo nome:",
                                               initialvalue=nv.get(), parent=top)
                if nuovo and nuovo.strip():
                    self.mostri_personalizzati[idx]["nome"] = nuovo.strip()
                    nv.set(nuovo.strip())
            lbl.bind("<Button-1>", rinomina_mostro)
            lbl.bind("<Enter>", lambda e, w=lbl: w.config(bg=BTN_HOV))
            lbl.bind("<Leave>", lambda e, w=lbl: w.config(bg=BTN))
            tk.Label(riga, text="MOD", font=("Georgia", 9),
                     bg=CARD, fg=TESTO_DIM).pack(side="left", padx=(8,2))
            me = tk.Entry(riga, width=4, justify="center", font=("Consolas", 12),
                          bg=CARD2, fg=TESTO, insertbackground=TESTO,
                          relief="flat", highlightthickness=1, highlightbackground=TESTO_DIM)
            me.insert(0, str(m["mod"])); me.pack(side="left", padx=4)
            mod_entries_m.append(me)
        def salva_mostri():
            for i2, (nv2, me2) in enumerate(zip(nome_vars_m, mod_entries_m)):
                self.mostri_personalizzati[i2]["nome"] = nv2.get()
                try:
                    self.mostri_personalizzati[i2]["mod"] = int(me2.get())
                except ValueError:
                    self.mostri_personalizzati[i2]["mod"] = 0
            self._salva_stato_ui(); top.destroy()
        self._btn(top, "💾  Salva e chiudi", salva_mostri).pack(fill="x", padx=14, pady=10)

    def _tira(self):
        risultati = []
        for i in range(len(self.dati["nomi"])):
            if i < len(self.checkbox_vars) and self.checkbox_vars[i].get():
                try:
                    mod = int(self.mod_entries[i].get())
                except ValueError:
                    mod = 0
                tiro = _random.randint(1, 20)
                nat20 = (tiro == 20)
                risultati.append((self.dati["nomi"][i], tiro + mod, nat20, "giocatore"))
        n = self.numero_mostri.get()
        for i in range(n):
            if i < len(self.mostri_personalizzati):
                nome = self.mostri_personalizzati[i]["nome"]
                mod  = self.mostri_personalizzati[i]["mod"]
            else:
                nome, mod = f"Mostro {i+1}", 0
            tiro = _random.randint(1, 20)
            nat20 = (tiro == 20)
            risultati.append((nome, tiro + mod, nat20, "mostro"))
        risultati.sort(key=lambda x: (not x[2], -x[1]))

        self.lista.delete(0, tk.END)
        for pos, (nome, totale, nat20, tipo) in enumerate(risultati, 1):
            simbolo = "🗡" if tipo == "mostro" else "★"
            riga    = f"  {pos}.  {simbolo}  {nome:<18}  →  {totale}"
            self.lista.insert(tk.END, riga)
            if nat20:
                self.lista.itemconfig(tk.END, fg=GREEN)
            elif tipo == "mostro":
                self.lista.itemconfig(tk.END, fg=ACCENT)
            else:
                self.lista.itemconfig(tk.END, fg=TESTO)

        # ── Sincronizza le iniziative con i token in battaglia ────────────────
        self._applica_iniziative_a_battaglia(risultati)

    def _applica_iniziative_a_battaglia(self, risultati):
        """Aggiorna il campo iniziativa di ogni token in battaglia in base al tiro."""
        if not self._app:
            return
        # Mappa nome → punteggio totale
        mappa = {nome: totale for (nome, totale, _, _) in risultati}
        aggiornati = 0
        for tok in self._app.tokens:
            if tok.nome in mappa:
                tok.iniziativa = mappa[tok.nome]
                aggiornati += 1
        if aggiornati:
            self._app._salva_stato()
            self._app._disegna_tutto()

    def _azzera(self):
        self.lista.delete(0, tk.END)

    def _card_label(self, parent, testo):
        tk.Label(parent, text=testo, font=("Georgia", 10, "bold"),
                 bg=BG, fg=GOLD, anchor="w").pack(fill="x", pady=(6,2))

    def _btn(self, parent, testo, cmd, w=None, fg=None, big=False):
        kw = dict(text=testo, command=cmd,
                  font=("Georgia", 13, "bold") if big else ("Georgia", 11),
                  bg=BTN, fg=fg or (GOLD if big else TESTO),
                  activebackground=BTN_HOV, activeforeground=TESTO,
                  relief="flat", bd=0,
                  highlightbackground=CARD2, highlightthickness=1,
                  cursor="hand2", pady=10 if big else 6)
        if w: kw["width"] = w
        b = tk.Button(parent, **kw)
        b.bind("<Enter>", lambda e: b.config(bg=BTN_HOV))
        b.bind("<Leave>", lambda e: b.config(bg=BTN))
        b.bind("<ButtonPress-1>", lambda e: b.config(bg=CARD2))
        b.bind("<ButtonRelease-1>", lambda e: b.config(bg=BTN_HOV))
        return b

    def _carica_stato_ui(self):
        for i, var in enumerate(self.checkbox_vars):
            if i < len(self.dati["selezionati"]):
                var.set(self.dati["selezionati"][i])

    def _salva_stato_ui(self):
        self.dati["selezionati"] = [v.get() for v in self.checkbox_vars]
        self.dati["modificatori"] = []
        for e in self.mod_entries:
            try:
                self.dati["modificatori"].append(int(e.get()))
            except ValueError:
                self.dati["modificatori"].append(0)
        self.dati["numero_mostri"] = self.numero_mostri.get()
        self.dati["mostri"]        = list(self.mostri_personalizzati)
        _salva_init(self.dati)

    def _chiudi(self):
        self._salva_stato_ui()
        self.destroy()



class TokenDialog(tk.Toplevel):
    def __init__(self, parent, tipo="giocatore", token=None):
        super().__init__(parent)
        self.result  = None
        self._token  = token
        self._tipo   = tipo if not token else token.tipo
        self._img    = tk.StringVar(value=(token.img_path or "") if token else "")
        self._colore = token.colore if token else "#3498db"

        self.title("Nuovo Token" if not token else f"Modifica — {token.nome}")
        self.configure(bg=BG)
        self.resizable(False, False)
        self.grab_set()
        self._build()
        self.wait_window()

    def _build(self):
        pad = dict(padx=14, pady=4)

        tk.Label(self, text="NOME", bg=BG, fg=TESTO_DIM,
                 font=("Georgia", 9)).pack(anchor="w", **pad)
        self.e_nome = tk.Entry(self, font=("Georgia", 12),
                                bg=CARD2, fg=TESTO, insertbackground=TESTO,
                                relief="flat", highlightthickness=1,
                                highlightbackground=ACCENT, width=28)
        if self._token: self.e_nome.insert(0, self._token.nome)
        self.e_nome.pack(fill="x", **pad)

        row = tk.Frame(self, bg=BG); row.pack(fill="x", padx=14, pady=4)
        tk.Label(row, text="VELOCITÀ (m/turno)", bg=BG, fg=TESTO_DIM,
                 font=("Georgia", 9)).pack(side="left")
        self.e_vel = tk.Entry(row, width=7, font=("Consolas", 12),
                               bg=CARD2, fg=TESTO, insertbackground=TESTO,
                               relief="flat", justify="center")
        self.e_vel.insert(0, str(self._token.velocita if self._token else 9.0))
        self.e_vel.pack(side="left", padx=8)
        tk.Label(row, text="(es: 9  =  9 m)", bg=BG, fg=TESTO_DIM,
                 font=("Georgia", 8)).pack(side="left")

        # ── Velocità volo ─────────────────────────────────────────────────────
        row_volo = tk.Frame(self, bg=BG); row_volo.pack(fill="x", padx=14, pady=4)
        tk.Label(row_volo, text="🦅 VELOCITÀ VOLO (m/t)",
                 bg=BG, fg=TESTO_DIM, font=("Georgia", 9)).pack(side="left")
        self.e_volo = tk.Entry(row_volo, width=7, font=("Consolas", 12),
                                bg=CARD2, fg=TESTO, insertbackground=TESTO,
                                relief="flat", justify="center")
        val_volo = self._token.velocita_volo if self._token else 0.0
        self.e_volo.insert(0, str(val_volo))
        self.e_volo.pack(side="left", padx=8)
        tk.Label(row_volo, text="(0 = nessun volo)", bg=BG, fg=TESTO_DIM,
                 font=("Georgia", 8)).pack(side="left")

        # ── Velocità scavo ────────────────────────────────────────────────────
        row_scavo = tk.Frame(self, bg=BG); row_scavo.pack(fill="x", padx=14, pady=4)
        tk.Label(row_scavo, text="⛏ VELOCITÀ SCAVO (m/t)",
                 bg=BG, fg=TESTO_DIM, font=("Georgia", 9)).pack(side="left")
        self.e_scavo = tk.Entry(row_scavo, width=7, font=("Consolas", 12),
                                 bg=CARD2, fg=TESTO, insertbackground=TESTO,
                                 relief="flat", justify="center")
        val_scavo = self._token.velocita_scavo if self._token else 0.0
        self.e_scavo.insert(0, str(val_scavo))
        self.e_scavo.pack(side="left", padx=8)
        tk.Label(row_scavo, text="(0 = nessuno scavo)", bg=BG, fg=TESTO_DIM,
                 font=("Georgia", 8)).pack(side="left")

        row2 = tk.Frame(self, bg=BG); row2.pack(fill="x", padx=14, pady=4)
        tk.Label(row2, text="INIZIATIVA", bg=BG, fg=TESTO_DIM,
                 font=("Georgia", 9)).pack(side="left")
        self.e_init = tk.Entry(row2, width=5, font=("Consolas", 12),
                                bg=CARD2, fg=TESTO, insertbackground=TESTO,
                                relief="flat", justify="center")
        self.e_init.insert(0, str(self._token.iniziativa if self._token else 0))
        self.e_init.pack(side="left", padx=8)

        tk.Label(row2, text="DIMENSIONE (celle)", bg=BG, fg=TESTO_DIM,
                 font=("Georgia", 9)).pack(side="left", padx=(14, 0))
        self.e_size = tk.Entry(row2, width=3, font=("Consolas", 12),
                                bg=CARD2, fg=TESTO, insertbackground=TESTO,
                                relief="flat", justify="center")
        self.e_size.insert(0, str(self._token.size if self._token else 1))
        self.e_size.pack(side="left", padx=8)

        ir = tk.Frame(self, bg=BG); ir.pack(fill="x", padx=14, pady=4)
        tk.Label(ir, text="IMMAGINE TOKEN", bg=BG, fg=TESTO_DIM,
                 font=("Georgia", 9)).pack(side="left")
        tk.Button(ir, text="Scegli…", command=self._scegli_img,
                  bg=BTN, fg=TESTO, relief="flat", font=("Georgia", 9),
                  cursor="hand2").pack(side="left", padx=6)
        tk.Label(ir, textvariable=self._img, bg=BG, fg=TESTO_DIM,
                 font=("Consolas", 8), wraplength=160).pack(side="left")

        cr = tk.Frame(self, bg=BG); cr.pack(fill="x", padx=14, pady=4)
        tk.Label(cr, text="COLORE BASE", bg=BG, fg=TESTO_DIM,
                 font=("Georgia", 9)).pack(side="left")
        self._btn_col = tk.Button(cr, text="       ",
                                   bg=self._colore, relief="flat",
                                   cursor="hand2", command=self._scegli_colore)
        self._btn_col.pack(side="left", padx=8)

        br = tk.Frame(self, bg=BG); br.pack(fill="x", padx=14, pady=14)
        tk.Button(br, text="✓  Salva", command=self._salva,
                  bg=GREEN, fg="#000", font=("Georgia", 11, "bold"),
                  relief="flat", padx=16, pady=6, cursor="hand2").pack(side="left")
        tk.Button(br, text="✕  Annulla", command=self.destroy,
                  bg=BTN, fg=TESTO, font=("Georgia", 11),
                  relief="flat", padx=12, pady=6, cursor="hand2").pack(side="left", padx=10)

    def _scegli_img(self):
        p = filedialog.askopenfilename(
            title="Immagine token",
            filetypes=[("Immagini", "*.png *.jpg *.jpeg *.bmp *.gif *.webp"),
                       ("Tutti", "*.*")])
        if p: self._img.set(p)

    def _scegli_colore(self):
        col = colorchooser.askcolor(color=self._colore, parent=self)[1]
        if col:
            self._colore = col
            self._btn_col.config(bg=col)

    def _salva(self):
        nome = self.e_nome.get().strip()
        if not nome:
            messagebox.showwarning("Attenzione", "Inserisci un nome!", parent=self)
            return
        try:
            vel   = float(self.e_vel.get())
            volo  = float(self.e_volo.get())
            scavo = float(self.e_scavo.get())
            init  = int(self.e_init.get())
            size  = max(1, int(self.e_size.get()))
        except ValueError:
            messagebox.showwarning("Attenzione", "Valori numerici non validi.", parent=self)
            return
        self.result = dict(
            nome=nome, velocita=vel, iniziativa=init, size=size,
            velocita_volo=volo, velocita_scavo=scavo,
            img_path=self._img.get().strip() or None,
            colore=self._colore,
        )
        self.destroy()


# ─── Avvio ────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    root = tk.Tk()
    App(root)
    root.mainloop()