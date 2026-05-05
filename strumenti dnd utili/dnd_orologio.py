"""
╔══════════════════════════════════════════════╗
║     CRONOMETRO DELL'AVVENTURA  — D&D         ║
║  Avvia con:  python dnd_orologio.py          ║
╚══════════════════════════════════════════════╝

Dipendenze: solo librerie standard Python 3
  - tkinter  (incluso in Python su Windows/Mac/Linux)
  - json, os  (incluso)

Il file di salvataggio "dnd_salvataggio.json" viene
creato nella stessa cartella dello script.
"""

import tkinter as tk
from tkinter import font as tkfont
import json
import os

# ─── Percorso salvataggio ────────────────────────────────────────────────────
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
SAVE_FILE  = os.path.join(SCRIPT_DIR, "dnd_salvataggio.json")

# ─── Dati calendario ─────────────────────────────────────────────────────────
MESI       = ["Gennaio","Febbraio","Marzo","Aprile","Maggio","Giugno",
               "Luglio","Agosto","Settembre","Ottobre","Novembre","Dicembre"]
GIORNI_MESE = [31,28,31,30,31,30,31,31,30,31,30,31]
GIORNI_SETT = ["Lunedì","Martedì","Mercoledì","Giovedì","Venerdì","Sabato","Domenica"]

# Stagioni semplificate: solo Estate e Inverno
# Estate  = Giu Lug Ago       (mesi 5 6 7)
# Inverno = Dic Gen Feb       (mesi 11 0 1)
# Primavera/Autunno → transizione
def get_stagione(mese):
    if mese in (5, 6, 7):
        return "Estate", "#e8a020"
    elif mese in (11, 0, 1):
        return "Inverno", "#7ec8e3"
    elif mese in (2, 3, 4):
        return "Primavera", "#b0c94e"
    else:
        return "Autunno", "#c77b2a"

def get_periodo(minuti_totali):
    m = minuti_totali % 1440
    if   m <  360: return "Notte fonda"
    elif m <  480: return "Alba"
    elif m <  720: return "Mattino"
    elif m <  840: return "Mezzogiorno"
    elif m < 1080: return "Pomeriggio"
    elif m < 1200: return "Tramonto"
    elif m < 1320: return "Sera"
    else:           return "Notte"

# ─── Stato ───────────────────────────────────────────────────────────────────
STATO_DEFAULT = {
    "minuti": 360,   # minuti dall'inizio della giornata (0-1439)
    "giorno": 1,
    "mese":   0,
    "anno":   1,
    "giorno_sett": 0,
    "log": []
}

def carica_stato():
    if os.path.exists(SAVE_FILE):
        try:
            with open(SAVE_FILE, "r", encoding="utf-8") as f:
                dati = json.load(f)
            # Assicura campi mancanti per compatibilità con vecchie versioni
            for k, v in STATO_DEFAULT.items():
                dati.setdefault(k, v)
            return dati
        except Exception:
            pass
    return dict(STATO_DEFAULT)

def salva_stato(stato):
    try:
        with open(SAVE_FILE, "w", encoding="utf-8") as f:
            json.dump(stato, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"Errore salvataggio: {e}")

# ─── Logica calendario ────────────────────────────────────────────────────────
def normalizza_giorni(s):
    """Aggiusta giorno/mese/anno dopo modifiche ai giorni."""
    while True:
        dim = GIORNI_MESE[s["mese"]]
        if s["giorno"] > dim:
            s["giorno"] -= dim
            s["mese"] += 1
            if s["mese"] > 11:
                s["mese"] = 0
                s["anno"] += 1
        elif s["giorno"] < 1:
            s["mese"] -= 1
            if s["mese"] < 0:
                s["mese"] = 11
                s["anno"] = max(1, s["anno"] - 1)
            s["giorno"] += GIORNI_MESE[s["mese"]]
        else:
            break

def avanza_minuti(s, delta):
    s["minuti"] += delta
    while s["minuti"] >= 1440:
        s["minuti"] -= 1440
        s["giorno"] += 1
        s["giorno_sett"] = (s["giorno_sett"] + 1) % 7
        normalizza_giorni(s)
    while s["minuti"] < 0:
        s["minuti"] += 1440
        s["giorno"] -= 1
        s["giorno_sett"] = (s["giorno_sett"] - 1) % 7
        normalizza_giorni(s)

def avanza_giorni(s, delta):
    s["giorno"] += delta
    s["giorno_sett"] = (s["giorno_sett"] + delta) % 7
    normalizza_giorni(s)

def avanza_mesi(s, delta):
    s["mese"] += delta
    while s["mese"] > 11:
        s["mese"] -= 12
        s["anno"] += 1
    while s["mese"] < 0:
        s["mese"] += 12
        s["anno"] = max(1, s["anno"] - 1)
    dim = GIORNI_MESE[s["mese"]]
    if s["giorno"] > dim:
        s["giorno"] = dim

def avanza_anni(s, delta):
    s["anno"] = max(1, s["anno"] + delta)

def timestamp_str(s):
    h = (s["minuti"] // 60) % 24
    m = s["minuti"] % 60
    return f"{h:02d}:{m:02d}  {s['giorno']} {MESI[s['mese']]}  Anno {s['anno']}"

# ─── GUI ─────────────────────────────────────────────────────────────────────
class AppDnD:
    BG        = "#1a1a2e"
    CARD      = "#16213e"
    CARD2     = "#0f3460"
    GOLD      = "#c9a84c"
    GOLD_LIGHT= "#f0c060"
    TESTO     = "#e8e0d0"
    TESTO_DIM = "#8a7f70"
    ROSSO     = "#c0392b"
    BTN_BG    = "#1e2a4a"
    BTN_HOV   = "#2a3a60"
    BTN_ACT   = "#0f3460"

    def __init__(self, root):
        self.root  = root
        self.stato = carica_stato()

        root.title("Cronometro dell'Avventura — D&D")
        root.configure(bg=self.BG)
        root.resizable(False, False)

        # Font
        self.f_titolo  = tkfont.Font(family="Georgia", size=13, weight="bold")
        self.f_orologio= tkfont.Font(family="Courier New", size=44, weight="bold")
        self.f_data    = tkfont.Font(family="Georgia", size=13)
        self.f_badge   = tkfont.Font(family="Georgia", size=10, slant="italic")
        self.f_btn     = tkfont.Font(family="Georgia", size=10)
        self.f_label   = tkfont.Font(family="Georgia", size=9, weight="bold")
        self.f_log     = tkfont.Font(family="Courier New", size=9)
        self.f_custom  = tkfont.Font(family="Georgia", size=10)

        self._build_ui()
        self._aggiorna()

    # ── Costruzione UI ────────────────────────────────────────────────────────
    def _build_ui(self):
        pad = dict(padx=12, pady=6)

        # ── Titolo
        tk.Label(self.root, text="✦  CRONOMETRO DELL'AVVENTURA  ✦",
                 font=self.f_titolo, bg=self.BG, fg=self.GOLD).pack(pady=(14,2))
        tk.Label(self.root, text="Registro del tempo della campagna",
                 font=self.f_badge, bg=self.BG, fg=self.TESTO_DIM).pack(pady=(0,8))

        # ── Card principale (orologio + data)
        card = tk.Frame(self.root, bg=self.CARD, bd=0, relief="flat",
                        highlightbackground=self.GOLD, highlightthickness=1)
        card.pack(fill="x", padx=16, pady=4)

        self.lbl_ora = tk.Label(card, text="06:00", font=self.f_orologio,
                                bg=self.CARD, fg=self.GOLD_LIGHT)
        self.lbl_ora.pack(pady=(14,2))

        self.lbl_periodo = tk.Label(card, text="", font=self.f_badge,
                                    bg=self.CARD, fg=self.TESTO_DIM)
        self.lbl_periodo.pack()

        self.lbl_data = tk.Label(card, text="", font=self.f_data,
                                 bg=self.CARD, fg=self.TESTO)
        self.lbl_data.pack(pady=4)

        self.lbl_stagione = tk.Label(card, text="", font=self.f_badge,
                                     bg=self.CARD, fg=self.TESTO_DIM)
        self.lbl_stagione.pack(pady=(0,12))

        # ── Controlli (3 colonne)
        frame_ctrl = tk.Frame(self.root, bg=self.BG)
        frame_ctrl.pack(fill="x", padx=16, pady=6)

        cols = [
            ("ORA",   [("−30 min", lambda: self._avanza_m(-30)),
                       ("+30 min", lambda: self._avanza_m(30)),
                       ("−1 ora",  lambda: self._avanza_m(-60)),
                       ("+1 ora",  lambda: self._avanza_m(60))]),
            ("GIORNO",[("−1 giorno", lambda: self._avanza_g(-1)),
                       ("+1 giorno", lambda: self._avanza_g(1)),
                       ("−7 giorni", lambda: self._avanza_g(-7)),
                       ("+7 giorni", lambda: self._avanza_g(7))]),
            ("PERIODO",[("−1 mese",  lambda: self._avanza_mes(-1)),
                        ("+1 mese",  lambda: self._avanza_mes(1)),
                        ("−1 anno",  lambda: self._avanza_a(-1)),
                        ("+1 anno",  lambda: self._avanza_a(1))]),
        ]

        for col_idx, (label, btns) in enumerate(cols):
            grp = tk.Frame(frame_ctrl, bg=self.CARD2, bd=0,
                           highlightbackground="#2a3a60", highlightthickness=1)
            grp.grid(row=0, column=col_idx, padx=4, sticky="nsew")
            frame_ctrl.columnconfigure(col_idx, weight=1)

            tk.Label(grp, text=label, font=self.f_label,
                     bg=self.CARD2, fg=self.GOLD).pack(pady=(8,4))

            for i in range(0, len(btns), 2):
                row_f = tk.Frame(grp, bg=self.CARD2)
                row_f.pack(fill="x", padx=6, pady=2)
                for txt, cmd in btns[i:i+2]:
                    self._btn(row_f, txt, cmd).pack(side="left", expand=True,
                                                     fill="x", padx=2)
            tk.Frame(grp, height=8, bg=self.CARD2).pack()

        # ── Avanzamento personalizzato
        frame_custom = tk.Frame(self.root, bg=self.CARD,
                                highlightbackground="#2a3a60", highlightthickness=1)
        frame_custom.pack(fill="x", padx=16, pady=4)

        tk.Label(frame_custom, text="AVANZAMENTO PERSONALIZZATO",
                 font=self.f_label, bg=self.CARD, fg=self.GOLD).pack(pady=(8,4))

        inner = tk.Frame(frame_custom, bg=self.CARD)
        inner.pack(pady=(0,10))

        self.custom_val = tk.StringVar(value="4")
        ent = tk.Entry(inner, textvariable=self.custom_val, width=5,
                       font=self.f_custom, bg=self.BTN_BG, fg=self.TESTO,
                       insertbackground=self.TESTO, relief="flat",
                       highlightbackground=self.GOLD, highlightthickness=1,
                       justify="center")
        ent.pack(side="left", padx=4)

        self.custom_unit = tk.StringVar(value="ore")
        opt = tk.OptionMenu(inner, self.custom_unit,
                            "minuti", "ore", "giorni", "mesi", "anni")
        opt.config(font=self.f_custom, bg=self.BTN_BG, fg=self.TESTO,
                   activebackground=self.BTN_HOV, activeforeground=self.TESTO,
                   relief="flat", bd=0, highlightthickness=0)
        opt["menu"].config(bg=self.BTN_BG, fg=self.TESTO, font=self.f_custom)
        opt.pack(side="left", padx=4)

        self._btn(inner, "−", lambda: self._avanza_custom(-1),
                  w=4).pack(side="left", padx=2)
        self._btn(inner, "+", lambda: self._avanza_custom(1),
                  w=4).pack(side="left", padx=2)

        # ── Reset
        self._btn(self.root, "↺  Reimposta al giorno 1, Anno 1, ore 06:00",
                  self._reset, fg=self.TESTO_DIM).pack(fill="x", padx=16, pady=4)

        # ── Log
        log_frame = tk.Frame(self.root, bg=self.CARD,
                             highlightbackground="#2a3a60", highlightthickness=1)
        log_frame.pack(fill="x", padx=16, pady=(4,14))

        hdr = tk.Frame(log_frame, bg=self.CARD)
        hdr.pack(fill="x", padx=8, pady=(6,2))
        tk.Label(hdr, text="CRONACA DEGLI EVENTI",
                 font=self.f_label, bg=self.CARD, fg=self.GOLD).pack(side="left")
        self._btn(hdr, "cancella", self._cancella_log,
                  fg=self.TESTO_DIM).pack(side="right")

        self.log_text = tk.Text(log_frame, height=6, font=self.f_log,
                                bg=self.BTN_BG, fg=self.TESTO_DIM,
                                relief="flat", bd=0, state="disabled",
                                wrap="word", selectbackground=self.CARD2)
        self.log_text.pack(fill="x", padx=8, pady=(0,8))

    def _btn(self, parent, testo, cmd, w=None, fg=None):
        """Crea un bottone stilizzato."""
        kw = dict(text=testo, command=cmd, font=self.f_btn,
                  bg=self.BTN_BG, fg=fg or self.TESTO,
                  activebackground=self.BTN_HOV, activeforeground=self.TESTO,
                  relief="flat", bd=0,
                  highlightbackground="#2a3a60", highlightthickness=1,
                  cursor="hand2", pady=5)
        if w: kw["width"] = w
        b = tk.Button(parent, **kw)
        b.bind("<Enter>", lambda e: b.config(bg=self.BTN_HOV))
        b.bind("<Leave>", lambda e: b.config(bg=self.BTN_BG))
        b.bind("<ButtonPress-1>",   lambda e: b.config(bg=self.BTN_ACT))
        b.bind("<ButtonRelease-1>", lambda e: b.config(bg=self.BTN_HOV))
        return b

    # ── Aggiornamento display ─────────────────────────────────────────────────
    def _aggiorna(self):
        s = self.stato
        h = (s["minuti"] // 60) % 24
        m = s["minuti"] % 60
        self.lbl_ora.config(text=f"{h:02d}:{m:02d}")
        self.lbl_periodo.config(text=get_periodo(s["minuti"]))
        gsett = GIORNI_SETT[s["giorno_sett"] % 7]
        self.lbl_data.config(
            text=f"{gsett},  {s['giorno']} {MESI[s['mese']]}  –  Anno {s['anno']}"
        )
        nome_stagione, colore = get_stagione(s["mese"])
        self.lbl_stagione.config(text=f"● {nome_stagione}", fg=colore)
        self._aggiorna_log()

    def _aggiorna_log(self):
        self.log_text.config(state="normal")
        self.log_text.delete("1.0", "end")
        if not self.stato["log"]:
            self.log_text.insert("end", "  Nessun evento ancora registrato...")
        else:
            for voce in self.stato["log"]:
                self.log_text.insert("end", f"  {voce}\n")
        self.log_text.config(state="disabled")

    def _aggiungi_log(self, msg):
        ts = timestamp_str(self.stato)
        voce = f"[{ts}]  {msg}"
        self.stato["log"].insert(0, voce)
        if len(self.stato["log"]) > 30:
            self.stato["log"] = self.stato["log"][:30]

    # ── Azioni ────────────────────────────────────────────────────────────────
    def _avanza_m(self, delta):
        avanza_minuti(self.stato, delta)
        label = f"+{abs(delta)} min" if delta > 0 else f"−{abs(delta)} min"
        if abs(delta) == 60:
            label = "+1 ora" if delta > 0 else "−1 ora"
        self._aggiungi_log(f"Avanzato {label}")
        self._salva_e_aggiorna()

    def _avanza_g(self, delta):
        avanza_giorni(self.stato, delta)
        label = f"+{delta} {'giorno' if abs(delta)==1 else 'giorni'}" if delta > 0 \
                else f"−{abs(delta)} {'giorno' if abs(delta)==1 else 'giorni'}"
        self._aggiungi_log(f"Avanzato {label}")
        self._salva_e_aggiorna()

    def _avanza_mes(self, delta):
        avanza_mesi(self.stato, delta)
        label = f"+{delta} {'mese' if abs(delta)==1 else 'mesi'}" if delta > 0 \
                else f"−{abs(delta)} {'mese' if abs(delta)==1 else 'mesi'}"
        self._aggiungi_log(f"Avanzato {label}")
        self._salva_e_aggiorna()

    def _avanza_a(self, delta):
        avanza_anni(self.stato, delta)
        label = f"+{delta} {'anno' if abs(delta)==1 else 'anni'}" if delta > 0 \
                else f"−{abs(delta)} {'anno' if abs(delta)==1 else 'anni'}"
        self._aggiungi_log(f"Avanzato {label}")
        self._salva_e_aggiorna()

    def _avanza_custom(self, segno):
        try:
            val = int(self.custom_val.get())
        except ValueError:
            return
        unit = self.custom_unit.get()
        n = segno * val
        mappa = {
            "minuti":  lambda: avanza_minuti(self.stato, n),
            "ore":     lambda: avanza_minuti(self.stato, n * 60),
            "giorni":  lambda: avanza_giorni(self.stato, n),
            "mesi":    lambda: avanza_mesi(self.stato, n),
            "anni":    lambda: avanza_anni(self.stato, n),
        }
        mappa[unit]()
        simbolo = "+" if n >= 0 else "−"
        self._aggiungi_log(f"Avanzato {simbolo}{abs(n)} {unit}")
        self._salva_e_aggiorna()

    def _reset(self):
        self.stato.update(STATO_DEFAULT)
        self.stato["log"] = list(STATO_DEFAULT["log"])
        self._aggiungi_log("Tempo reimpostato")
        self._salva_e_aggiorna()

    def _cancella_log(self):
        self.stato["log"] = []
        self._salva_e_aggiorna()

    def _salva_e_aggiorna(self):
        salva_stato(self.stato)
        self._aggiorna()


# ─── Avvio ───────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    root = tk.Tk()
    app  = AppDnD(root)
    root.mainloop()
