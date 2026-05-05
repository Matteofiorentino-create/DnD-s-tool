"""
╔══════════════════════════════════════════════╗
║       INIZIATIVA D&D  — Tracker              ║
║  Avvia con:  python iniziativa.py            ║
╚══════════════════════════════════════════════╝
Salvataggio automatico in  iniziativa_salvataggio.json
"""

import tkinter as tk
from tkinter import simpledialog, messagebox
import random
import json
import os

# ─── Salvataggio ─────────────────────────────────────────────────────────────
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
SAVE_FILE   = os.path.join(SCRIPT_DIR, "iniziativa_salvataggio.json")

DEFAULT_NOMI = ["Giocatore 1", "Giocatore 2", "Giocatore 3",
                "Giocatore 4", "Giocatore 5", "Giocatore 6",
                "Giocatore 7", "Giocatore 8"]

def carica():
    if os.path.exists(SAVE_FILE):
        try:
            with open(SAVE_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {
        "nomi": list(DEFAULT_NOMI),
        "modificatori": [0] * 8,
        "selezionati": [False] * 8,
        "numero_mostri": 0,
        "mostri": []
    }

def salva(dati):
    try:
        with open(SAVE_FILE, "w", encoding="utf-8") as f:
            json.dump(dati, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"Errore salvataggio: {e}")

# ─── Colori ──────────────────────────────────────────────────────────────────
BG        = "#12111a"
CARD      = "#1c1b2e"
CARD2     = "#252438"
ACCENT    = "#c792ea"
GOLD      = "#f0c060"
TESTO     = "#e8e4f0"
TESTO_DIM = "#7a7590"
BTN       = "#2e2d45"
BTN_HOV   = "#3e3c5e"
BTN_ACT   = "#1a1930"
GREEN20   = "#2ecc71"
RED_DEL   = "#c0392b"

# ─── App ─────────────────────────────────────────────────────────────────────
class App:
    def __init__(self, root):
        self.root = root
        self.dati = carica()

        # Assicura 8 slot
        for lst in ("nomi", "modificatori", "selezionati"):
            while len(self.dati[lst]) < 8:
                self.dati[lst].append(DEFAULT_NOMI[len(self.dati[lst])]
                                      if lst == "nomi"
                                      else (0 if lst == "modificatori" else False))

        self.mostri_personalizzati = self.dati.get("mostri", [])

        root.title("Iniziativa D&D")
        root.configure(bg=BG)
        root.geometry("960x660")
        root.resizable(True, True)
        root.protocol("WM_DELETE_WINDOW", self._chiudi)

        self._build()
        self._carica_stato_ui()

    # ── Costruzione UI ────────────────────────────────────────────────────────
    def _build(self):
        # Titolo
        hdr = tk.Frame(self.root, bg=CARD, pady=10)
        hdr.pack(fill="x")
        tk.Label(hdr, text="⚔  TRACKER INIZIATIVA  ⚔",
                 font=("Georgia", 17, "bold"), bg=CARD, fg=GOLD).pack()
        tk.Label(hdr, text="Dungeons & Dragons",
                 font=("Georgia", 10, "italic"), bg=CARD, fg=TESTO_DIM).pack()

        # Corpo a due colonne
        corpo = tk.Frame(self.root, bg=BG)
        corpo.pack(fill="both", expand=True, padx=14, pady=10)

        col_sx = tk.Frame(corpo, bg=BG)
        col_sx.pack(side="left", fill="both", expand=True, padx=(0,7))

        col_dx = tk.Frame(corpo, bg=BG)
        col_dx.pack(side="right", fill="both", expand=True, padx=(7,0))

        # ── Giocatori
        self._card_label(col_sx, "GIOCATORI")
        self.frame_giocatori = tk.Frame(col_sx, bg=CARD)
        self.frame_giocatori.pack(fill="x", pady=(0,6))
        self._build_giocatori()

        btn_add = self._btn(col_sx, "+ Aggiungi giocatore", self._aggiungi_giocatore,
                            fg=TESTO_DIM)
        btn_add.pack(fill="x", pady=(0,10))

        # ── Mostri
        self._card_label(col_sx, "MOSTRI")
        card_m = tk.Frame(col_sx, bg=CARD)
        card_m.pack(fill="x", pady=(0,6))

        self.numero_mostri = tk.IntVar(value=self.dati.get("numero_mostri", 0))
        cnt = tk.Frame(card_m, bg=CARD)
        cnt.pack(pady=8)

        self._btn(cnt, "➖", self._dim_mostri, w=3).pack(side="left", padx=4)
        tk.Label(cnt, textvariable=self.numero_mostri,
                 font=("Courier New", 20, "bold"),
                 bg=CARD, fg=TESTO, width=3).pack(side="left")
        self._btn(cnt, "➕", self._aum_mostri, w=3).pack(side="left", padx=4)
        self._btn(cnt, "⚙", self._modifica_mostri, w=3).pack(side="left", padx=10)

        # ── Tira
        self._btn(col_sx, "🎲  TIRA INIZIATIVA",
                  self._tira, big=True).pack(fill="x", pady=6)
        self._btn(col_sx, "↺  Azzera risultati",
                  self._azzera, fg=TESTO_DIM).pack(fill="x")

        # ── Risultati
        self._card_label(col_dx, "ORDINE DI INIZIATIVA")
        frame_ris = tk.Frame(col_dx, bg=CARD)
        frame_ris.pack(fill="both", expand=True)

        self.lista = tk.Listbox(frame_ris, bg="#0e0d1a", fg=TESTO,
                                font=("Consolas", 14), selectbackground=CARD2,
                                borderwidth=0, highlightthickness=0,
                                activestyle="none")
        self.lista.pack(fill="both", expand=True, padx=10, pady=10)

        sb = tk.Scrollbar(frame_ris, command=self.lista.yview, bg=CARD2)
        self.lista.config(yscrollcommand=sb.set)

    # ── Giocatori ─────────────────────────────────────────────────────────────
    def _build_giocatori(self):
        for w in self.frame_giocatori.winfo_children():
            w.destroy()

        self.checkbox_vars   = []
        self.nome_vars       = []
        self.mod_entries     = []

        for i, nome in enumerate(self.dati["nomi"]):
            self._riga_giocatore(i, nome)

    def _riga_giocatore(self, i, nome):
        riga = tk.Frame(self.frame_giocatori, bg=CARD)
        riga.pack(fill="x", pady=2, padx=8)

        # Checkbox on/off
        var = tk.BooleanVar(value=self.dati["selezionati"][i])
        cb = tk.Checkbutton(riga, variable=var,
                            bg=BTN, activebackground=BTN_HOV,
                            selectcolor=CARD2,
                            indicatoron=0, padx=8, pady=6,
                            relief="flat", bd=0,
                            text="✓", fg=ACCENT,
                            font=("Arial", 12, "bold"),
                            width=2,
                            command=self._salva_stato_ui)
        cb.pack(side="left", padx=(0,6))
        self.checkbox_vars.append(var)

        # Nome (Label cliccabile → rinomina)
        nome_var = tk.StringVar(value=nome)
        self.nome_vars.append(nome_var)

        lbl_nome = tk.Label(riga, textvariable=nome_var,
                            font=("Georgia", 13, "bold"),
                            bg=BTN, fg=TESTO,
                            anchor="w", width=14, padx=8, pady=5,
                            cursor="hand2")
        lbl_nome.pack(side="left")
        lbl_nome.bind("<Button-1>", lambda e, idx=i: self._rinomina(idx))
        lbl_nome.bind("<Enter>", lambda e, w=lbl_nome: w.config(bg=BTN_HOV))
        lbl_nome.bind("<Leave>", lambda e, w=lbl_nome: w.config(bg=BTN))

        # Etichetta MOD
        tk.Label(riga, text="MOD", font=("Georgia", 9),
                 bg=CARD, fg=TESTO_DIM).pack(side="left", padx=(8,2))

        # Modificatore
        mod_val = self.dati["modificatori"][i] if i < len(self.dati["modificatori"]) else 0
        ent = tk.Entry(riga, width=4, justify="center",
                       font=("Consolas", 13),
                       bg=CARD2, fg=TESTO, insertbackground=TESTO,
                       relief="flat", highlightthickness=1,
                       highlightbackground=TESTO_DIM,
                       highlightcolor=ACCENT)
        ent.insert(0, str(mod_val))
        ent.pack(side="left", padx=4)
        ent.bind("<FocusOut>", lambda e: self._salva_stato_ui())
        self.mod_entries.append(ent)

        # Bottone elimina
        btn_del = tk.Label(riga, text="✕", font=("Arial", 12, "bold"),
                           bg=CARD, fg=TESTO_DIM, cursor="hand2", padx=6)
        btn_del.pack(side="right")
        btn_del.bind("<Button-1>", lambda e, idx=i: self._rimuovi_giocatore(idx))
        btn_del.bind("<Enter>", lambda e, w=btn_del: w.config(fg=RED_DEL))
        btn_del.bind("<Leave>", lambda e, w=btn_del: w.config(fg=TESTO_DIM))

    def _rinomina(self, i):
        nuovo = simpledialog.askstring(
            "Rinomina",
            f"Nuovo nome per '{self.dati['nomi'][i]}':",
            initialvalue=self.dati["nomi"][i],
            parent=self.root
        )
        if nuovo and nuovo.strip():
            self.dati["nomi"][i] = nuovo.strip()
            self.nome_vars[i].set(nuovo.strip())
            self._salva_stato_ui()

    def _aggiungi_giocatore(self):
        nuovo = simpledialog.askstring(
            "Nuovo giocatore", "Nome del giocatore:", parent=self.root
        )
        if nuovo and nuovo.strip():
            self.dati["nomi"].append(nuovo.strip())
            self.dati["modificatori"].append(0)
            self.dati["selezionati"].append(False)
            self._build_giocatori()
            self._salva_stato_ui()

    def _rimuovi_giocatore(self, i):
        if len(self.dati["nomi"]) <= 1:
            messagebox.showinfo("Attenzione", "Devi avere almeno un giocatore.", parent=self.root)
            return
        self.dati["nomi"].pop(i)
        self.dati["modificatori"].pop(i)
        self.dati["selezionati"].pop(i)
        self._build_giocatori()
        self._salva_stato_ui()

    # ── Mostri ────────────────────────────────────────────────────────────────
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

        top = tk.Toplevel(self.root)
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
            riga = tk.Frame(frame_lista, bg=CARD)
            riga.pack(fill="x", pady=2)

            nv = tk.StringVar(value=m["nome"])
            nome_vars_m.append(nv)

            lbl = tk.Label(riga, textvariable=nv,
                           font=("Georgia", 12, "bold"),
                           bg=BTN, fg=TESTO, anchor="w",
                           width=16, padx=8, pady=5, cursor="hand2")
            lbl.pack(side="left")

            def rinomina_mostro(e, idx=i, nv=nv):
                nuovo = simpledialog.askstring(
                    "Rinomina", f"Nuovo nome:", initialvalue=nv.get(), parent=top)
                if nuovo and nuovo.strip():
                    self.mostri_personalizzati[idx]["nome"] = nuovo.strip()
                    nv.set(nuovo.strip())
            lbl.bind("<Button-1>", rinomina_mostro)
            lbl.bind("<Enter>", lambda e, w=lbl: w.config(bg=BTN_HOV))
            lbl.bind("<Leave>", lambda e, w=lbl: w.config(bg=BTN))

            tk.Label(riga, text="MOD", font=("Georgia", 9),
                     bg=CARD, fg=TESTO_DIM).pack(side="left", padx=(8,2))
            me = tk.Entry(riga, width=4, justify="center",
                          font=("Consolas", 12),
                          bg=CARD2, fg=TESTO, insertbackground=TESTO,
                          relief="flat", highlightthickness=1,
                          highlightbackground=TESTO_DIM)
            me.insert(0, str(m["mod"]))
            me.pack(side="left", padx=4)
            mod_entries_m.append(me)

        def salva_mostri():
            for i, (nv, me) in enumerate(zip(nome_vars_m, mod_entries_m)):
                self.mostri_personalizzati[i]["nome"] = nv.get()
                try:
                    self.mostri_personalizzati[i]["mod"] = int(me.get())
                except ValueError:
                    self.mostri_personalizzati[i]["mod"] = 0
            self._salva_stato_ui()
            top.destroy()

        self._btn(top, "💾  Salva e chiudi", salva_mostri).pack(
            fill="x", padx=14, pady=10)

    # ── Tiro iniziativa ───────────────────────────────────────────────────────
    def _tira(self):
        risultati = []
        for i in range(len(self.dati["nomi"])):
            if i < len(self.checkbox_vars) and self.checkbox_vars[i].get():
                try:
                    mod = int(self.mod_entries[i].get())
                except ValueError:
                    mod = 0
                tiro = random.randint(1, 20)
                nat20 = (tiro == 20)
                risultati.append((self.dati["nomi"][i], tiro + mod, nat20, "giocatore"))

        n = self.numero_mostri.get()
        for i in range(n):
            if i < len(self.mostri_personalizzati):
                nome = self.mostri_personalizzati[i]["nome"]
                mod  = self.mostri_personalizzati[i]["mod"]
            else:
                nome, mod = f"Mostro {i+1}", 0
            tiro  = random.randint(1, 20)
            nat20 = (tiro == 20)
            risultati.append((nome, tiro + mod, nat20, "mostro"))

        risultati.sort(key=lambda x: (not x[2], -x[1]))

        self.lista.delete(0, tk.END)
        for pos, (nome, totale, nat20, tipo) in enumerate(risultati, 1):
            simbolo = "🗡" if tipo == "mostro" else "★"
            riga    = f"  {pos}.  {simbolo}  {nome:<18}  →  {totale}"
            self.lista.insert(tk.END, riga)
            if nat20:
                self.lista.itemconfig(tk.END, fg=GREEN20)
            elif tipo == "mostro":
                self.lista.itemconfig(tk.END, fg=ACCENT)
            else:
                self.lista.itemconfig(tk.END, fg=TESTO)

    def _azzera(self):
        self.lista.delete(0, tk.END)

    # ── Helper UI ─────────────────────────────────────────────────────────────
    def _card_label(self, parent, testo):
        tk.Label(parent, text=testo,
                 font=("Georgia", 10, "bold"),
                 bg=BG, fg=GOLD,
                 anchor="w").pack(fill="x", pady=(6,2))

    def _btn(self, parent, testo, cmd, w=None, fg=None, big=False):
        kw = dict(
            text=testo, command=cmd,
            font=("Georgia", 13, "bold") if big else ("Georgia", 11),
            bg=BTN if big else BTN,
            fg=fg or (GOLD if big else TESTO),
            activebackground=BTN_HOV,
            activeforeground=TESTO,
            relief="flat", bd=0,
            highlightbackground=CARD2, highlightthickness=1,
            cursor="hand2",
            pady=10 if big else 6,
        )
        if w: kw["width"] = w
        b = tk.Button(parent, **kw)
        b.bind("<Enter>",         lambda e: b.config(bg=BTN_HOV))
        b.bind("<Leave>",         lambda e: b.config(bg=BTN))
        b.bind("<ButtonPress-1>", lambda e: b.config(bg=BTN_ACT))
        b.bind("<ButtonRelease-1>",lambda e:b.config(bg=BTN_HOV))
        return b

    # ── Salvataggio stato ─────────────────────────────────────────────────────
    def _carica_stato_ui(self):
        """Applica lo stato caricato ai widget già costruiti."""
        for i, var in enumerate(self.checkbox_vars):
            if i < len(self.dati["selezionati"]):
                var.set(self.dati["selezionati"][i])

    def _salva_stato_ui(self):
        """Legge i widget e salva su disco."""
        self.dati["selezionati"] = [v.get() for v in self.checkbox_vars]
        self.dati["modificatori"] = []
        for e in self.mod_entries:
            try:
                self.dati["modificatori"].append(int(e.get()))
            except ValueError:
                self.dati["modificatori"].append(0)
        self.dati["numero_mostri"] = self.numero_mostri.get()
        self.dati["mostri"]        = list(self.mostri_personalizzati)
        salva(self.dati)

    def _chiudi(self):
        self._salva_stato_ui()
        self.root.destroy()


# ─── Avvio ────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    root = tk.Tk()
    App(root)
    root.mainloop()
