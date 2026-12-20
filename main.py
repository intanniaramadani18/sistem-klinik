# ============================================================
# SEHATIA APOTEK - Sistem Informasi Penjualan dan Persediaan
# Aplikasi desktop edukasi: Python Tkinter + SQLite
# Jalankan: python main.py
# Login awal: admin / admin123
# ============================================================

import os
import sys
import sqlite3
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from datetime import datetime, date
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent
DB_PATH = APP_DIR / "apotek.db"
TAX_RATE = 0.05

# Warna aplikasi
BG = "#F6F1E7"
WHITE = "#FFFCF6"
NAVY = "#39483D"
NAVY2 = "#586B5A"
TEAL = "#9BAF88"
TEAL_DARK = "#82966F"
TEXT = "#3D4038"
MUTED = "#89877D"
BORDER = "#E7DECE"
RED = "#C87568"
ORANGE = "#C69A5A"
GREEN = "#718B68"
LIGHT_TEAL = "#EEF0E5"


def rupiah(value):
    return "Rp " + f"{float(value or 0):,.0f}".replace(",", ".")


def today():
    return date.today().strftime("%Y-%m-%d")


def db_connect():
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    return con


def init_db():
    with db_connect() as con:
        con.executescript("""
        CREATE TABLE IF NOT EXISTS users(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            full_name TEXT NOT NULL,
            role TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS medicines(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            code TEXT UNIQUE NOT NULL,
            name TEXT NOT NULL,
            category TEXT DEFAULT 'Umum',
            unit TEXT DEFAULT 'Strip',
            price REAL NOT NULL DEFAULT 0,
            stock INTEGER NOT NULL DEFAULT 0,
            min_stock INTEGER NOT NULL DEFAULT 5,
            expiry TEXT DEFAULT '',
            prescription_required INTEGER NOT NULL DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS customers(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            phone TEXT DEFAULT '',
            address TEXT DEFAULT ''
        );
        CREATE TABLE IF NOT EXISTS prescriptions(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            prescription_no TEXT UNIQUE NOT NULL,
            patient_name TEXT NOT NULL,
            doctor_name TEXT NOT NULL,
            prescription_date TEXT NOT NULL,
            notes TEXT DEFAULT '',
            status TEXT NOT NULL DEFAULT 'Menunggu Pemeriksaan',
            checked_by TEXT DEFAULT '',
            created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS prescription_items(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            prescription_id INTEGER NOT NULL,
            medicine_id INTEGER NOT NULL,
            qty INTEGER NOT NULL,
            usage_text TEXT DEFAULT '',
            note TEXT DEFAULT '',
            FOREIGN KEY(prescription_id) REFERENCES prescriptions(id) ON DELETE CASCADE,
            FOREIGN KEY(medicine_id) REFERENCES medicines(id)
        );
        CREATE TABLE IF NOT EXISTS sales(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            invoice TEXT UNIQUE NOT NULL,
            customer_name TEXT DEFAULT 'Umum',
            prescription_id INTEGER,
            subtotal REAL NOT NULL,
            tax REAL NOT NULL,
            total REAL NOT NULL,
            paid REAL NOT NULL,
            change_amount REAL NOT NULL,
            cashier TEXT NOT NULL,
            created_at TEXT NOT NULL,
            FOREIGN KEY(prescription_id) REFERENCES prescriptions(id)
        );
        CREATE TABLE IF NOT EXISTS sale_items(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            sale_id INTEGER NOT NULL,
            medicine_id INTEGER NOT NULL,
            medicine_name TEXT NOT NULL,
            qty INTEGER NOT NULL,
            price REAL NOT NULL,
            total REAL NOT NULL,
            FOREIGN KEY(sale_id) REFERENCES sales(id),
            FOREIGN KEY(medicine_id) REFERENCES medicines(id)
        );
        CREATE TABLE IF NOT EXISTS stock_logs(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            medicine_id INTEGER NOT NULL,
            movement TEXT NOT NULL,
            qty INTEGER NOT NULL,
            note TEXT DEFAULT '',
            created_at TEXT NOT NULL,
            user_name TEXT DEFAULT '',
            FOREIGN KEY(medicine_id) REFERENCES medicines(id)
        );
        """)
        # Akun awal
        con.execute("INSERT OR IGNORE INTO users(username,password,full_name,role) VALUES(?,?,?,?)",
                    ("admin", "admin123", "Administrator", "Admin"))
        con.execute("INSERT OR IGNORE INTO users(username,password,full_name,role) VALUES(?,?,?,?)",
                    ("kasir", "kasir123", "Petugas Kasir", "Kasir"))
        con.execute("INSERT OR IGNORE INTO users(username,password,full_name,role) VALUES(?,?,?,?)",
                    ("apoteker", "apoteker123", "Apoteker", "Apoteker"))
        # Data contoh hanya dimasukkan jika katalog masih kosong
        count = con.execute("SELECT COUNT(*) FROM medicines").fetchone()[0]
        if count == 0:
            samples = [
                ("OBT001","Paracetamol 500 mg","Obat Bebas","Strip",8000,60,10,"2027-08-30",0),
                ("OBT002","Vitamin C 500 mg","Vitamin","Strip",12000,45,8,"2027-11-15",0),
                ("OBT003","Antasida","Obat Bebas","Strip",7000,35,8,"2027-06-20",0),
                ("OBT004","Oralit","Obat Bebas","Sachet",2500,80,15,"2027-09-10",0),
                ("OBT005","OBH Sirup","Obat Bebas","Botol",18000,25,5,"2027-05-12",0),
                ("OBT006","Minyak Kayu Putih","Perawatan","Botol",15000,30,5,"2028-01-20",0),
                ("OBT007","Masker Medis","Alat Kesehatan","Box",22000,20,4,"2029-01-01",0),
                ("OBT008","Termometer Digital","Alat Kesehatan","Pcs",45000,10,2,"2030-01-01",0),
                ("OBT009","Amoxicillin 500 mg","Obat Resep","Kapsul",25000,20,5,"2027-04-30",1),
                ("OBT010","Obat resep contoh","Obat Resep","Strip",30000,12,3,"2027-07-30",1),
            ]
            con.executemany("""INSERT INTO medicines
                (code,name,category,unit,price,stock,min_stock,expiry,prescription_required)
                VALUES(?,?,?,?,?,?,?,?,?)""", samples)


class SehatiaApp:
    def __init__(self, root):
        self.root = root
        self.root.title("SEHATIA | Sistem Informasi Apotek")
        self.root.geometry("1380x850")
        self.root.minsize(1120, 700)
        self.root.configure(bg=BG)
        self.user = None
        self.cart = []
        self.cart_prescription_id = None
        self.current_page = None
        self.setup_style()
        self.login_screen()

    def setup_style(self):
        style = ttk.Style()
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure("Treeview", background=WHITE, fieldbackground=WHITE,
                        foreground=TEXT, rowheight=31, borderwidth=0,
                        font=("Segoe UI", 9))
        style.configure("Treeview.Heading", background="#EDF2F8", foreground=NAVY,
                        font=("Segoe UI", 9, "bold"), relief="flat", padding=8)
        style.map("Treeview", background=[("selected", "#DDF3F0")],
                  foreground=[("selected", NAVY)])
        style.configure("TCombobox", padding=7, font=("Segoe UI", 10))
        style.configure("TEntry", padding=7, font=("Segoe UI", 10))

    def clear(self):
        for w in self.root.winfo_children():
            w.destroy()

    def login_screen(self):
        self.clear()
        shell = tk.Frame(self.root, bg=BG)
        shell.pack(fill="both", expand=True)
        left = tk.Frame(shell, bg=NAVY, width=480)
        left.pack(side="left", fill="both")
        left.pack_propagate(False)
        tk.Label(left, text="✚", font=("Segoe UI", 48, "bold"), fg="#6DE0D3",
                 bg=NAVY).pack(anchor="w", padx=58, pady=(125, 8))
        tk.Label(left, text="SEHATIA", font=("Segoe UI", 30, "bold"),
                 fg=WHITE, bg=NAVY).pack(anchor="w", padx=58)
        tk.Label(left, text="Sistem Informasi Apotek", font=("Segoe UI", 13),
                 fg="#C8D6E8", bg=NAVY).pack(anchor="w", padx=60, pady=(4, 22))
        tk.Label(left, text="Kelola persediaan, resep, transaksi,\ndan laporan apotek dalam satu aplikasi.",
                 font=("Segoe UI", 12), fg="#D7E1EE", bg=NAVY,
                 justify="left").pack(anchor="w", padx=60)
        tk.Label(left, text="APLIKASI DEMO / TUGAS PEMROGRAMAN",
                 font=("Segoe UI", 8, "bold"), fg="#91A8C5", bg=NAVY).pack(
                     anchor="w", padx=60, side="bottom", pady=35)
        right = tk.Frame(shell, bg=BG)
        right.pack(side="left", fill="both", expand=True)
        card = tk.Frame(right, bg=WHITE, padx=48, pady=42,
                        highlightbackground=BORDER, highlightthickness=1)
        card.place(relx=.5, rely=.5, anchor="center")
        tk.Label(card, text="Selamat Datang", font=("Segoe UI", 23, "bold"),
                 fg=NAVY, bg=WHITE).pack(anchor="w")
        tk.Label(card, text="Silakan masuk ke akun SEHATIA Anda",
                 font=("Segoe UI", 10), fg=MUTED, bg=WHITE).pack(anchor="w", pady=(5, 28))
        tk.Label(card, text="Username", font=("Segoe UI", 9, "bold"),
                 fg=TEXT, bg=WHITE).pack(anchor="w")
        self.login_user = ttk.Entry(card, width=34)
        self.login_user.pack(fill="x", pady=(6, 17), ipady=5)
        tk.Label(card, text="Password", font=("Segoe UI", 9, "bold"),
                 fg=TEXT, bg=WHITE).pack(anchor="w")
        self.login_pass = ttk.Entry(card, width=34, show="●")
        self.login_pass.pack(fill="x", pady=(6, 22), ipady=5)
        self.login_pass.bind("<Return>", lambda e: self.do_login())
        tk.Button(card, text="MASUK KE DASHBOARD", command=self.do_login,
                  bg=TEAL, fg=WHITE, activebackground=TEAL_DARK,
                  activeforeground=WHITE, relief="flat", cursor="hand2",
                  font=("Segoe UI", 10, "bold"), pady=12).pack(fill="x")
        tk.Label(card, text="Demo: admin/admin123  •  kasir/kasir123  •  apoteker/apoteker123",
                 font=("Segoe UI", 8), fg=MUTED, bg=WHITE).pack(anchor="w", pady=(18, 0))
        self.login_user.focus_set()

    def do_login(self):
        username = self.login_user.get().strip()
        password = self.login_pass.get().strip()
        with db_connect() as con:
            row = con.execute("SELECT * FROM users WHERE username=? AND password=?",
                              (username, password)).fetchone()
        if not row:
            messagebox.showerror("Login gagal", "Username atau password tidak sesuai.")
            return
        self.user = dict(row)
        self.main_shell()
        self.show_page("Dashboard")

    def main_shell(self):
        self.clear()
        self.root.configure(bg=BG)
        self.sidebar = tk.Frame(self.root, bg=NAVY, width=238)
        self.sidebar.pack(side="left", fill="y")
        self.sidebar.pack_propagate(False)
        brand = tk.Frame(self.sidebar, bg=NAVY)
        brand.pack(fill="x", padx=22, pady=(25, 30))
        tk.Label(brand, text="✚", fg="#6DE0D3", bg=NAVY,
                 font=("Segoe UI", 25, "bold")).pack(side="left")
        tk.Label(brand, text="SEHATIA\nAPOTEK", fg=WHITE, bg=NAVY,
                 font=("Segoe UI", 13, "bold"), justify="left").pack(side="left", padx=10)
        tk.Label(self.sidebar, text="MENU UTAMA", bg=NAVY, fg="#8FA5C1",
                 font=("Segoe UI", 8, "bold")).pack(anchor="w", padx=24, pady=(0, 10))
        menus = [
            ("Dashboard", "▦"), ("Kasir / Penjualan", "▣"),
            ("Data Obat", "✚"), ("Resep Dokter", "▤"),
            ("Pelanggan", "♙"), ("Stok Masuk / Keluar", "⇄"),
            ("Laporan Penjualan", "▥"),
        ]
        self.nav_buttons = {}
        for name, icon in menus:
            b = tk.Button(self.sidebar, text=f"  {icon}   {name}", anchor="w",
                          command=lambda n=name: self.show_page(n),
                          bg=NAVY, fg="#D5E0ED", activebackground=NAVY2,
                          activeforeground=WHITE, relief="flat", bd=0,
                          font=("Segoe UI", 9), padx=18, pady=12, cursor="hand2")
            b.pack(fill="x", padx=10, pady=2)
            self.nav_buttons[name] = b
        bottom = tk.Frame(self.sidebar, bg=NAVY)
        bottom.pack(side="bottom", fill="x", padx=20, pady=22)
        tk.Label(bottom, text=f"{self.user['full_name']}\n{self.user['role']}",
                 bg=NAVY, fg=WHITE, font=("Segoe UI", 9, "bold"),
                 justify="left").pack(anchor="w", pady=(0, 12))
        tk.Button(bottom, text="↪  Keluar", command=self.logout, bg="#294568",
                  fg=WHITE, relief="flat", font=("Segoe UI", 9),
                  padx=12, pady=9, cursor="hand2").pack(fill="x")
        self.main_area = tk.Frame(self.root, bg=BG)
        self.main_area.pack(side="left", fill="both", expand=True)

    def logout(self):
        if messagebox.askyesno("Keluar", "Yakin ingin keluar dari aplikasi?"):
            self.user = None
            self.login_screen()

    def page_header(self, title, subtitle=""):
        head = tk.Frame(self.main_area, bg=BG)
        head.pack(fill="x", padx=30, pady=(24, 18))
        tk.Label(head, text=title, bg=BG, fg=NAVY,
                 font=("Segoe UI", 21, "bold")).pack(anchor="w")
        if subtitle:
            tk.Label(head, text=subtitle, bg=BG, fg=MUTED,
                     font=("Segoe UI", 9)).pack(anchor="w", pady=(4, 0))

    def content(self):
        body = tk.Frame(self.main_area, bg=BG)
        body.pack(fill="both", expand=True, padx=30, pady=(0, 25))
        return body

    def show_page(self, page):
        self.current_page = page
        for w in self.main_area.winfo_children():
            w.destroy()
        for name, btn in self.nav_buttons.items():
            btn.configure(bg=NAVY2 if name == page else NAVY,
                          fg=WHITE if name == page else "#D5E0ED")
        routes = {
            "Dashboard": self.page_dashboard,
            "Kasir / Penjualan": self.page_pos,
            "Data Obat": self.page_medicines,
            "Resep Dokter": self.page_prescriptions,
            "Pelanggan": self.page_customers,
            "Stok Masuk / Keluar": self.page_stock,
            "Laporan Penjualan": self.page_reports,
        }
        routes[page]()

    def card(self, parent, title, value, note, accent=TEAL):
        box = tk.Frame(parent, bg=WHITE, padx=18, pady=16,
                       highlightbackground=BORDER, highlightthickness=1)
        tk.Frame(box, bg=accent, width=4).pack(side="left", fill="y", padx=(0, 14))
        inner = tk.Frame(box, bg=WHITE)
        inner.pack(side="left", fill="both", expand=True)
        tk.Label(inner, text=title, bg=WHITE, fg=MUTED,
                 font=("Segoe UI", 9)).pack(anchor="w")
        tk.Label(inner, text=value, bg=WHITE, fg=NAVY,
                 font=("Segoe UI", 20, "bold")).pack(anchor="w", pady=4)
        tk.Label(inner, text=note, bg=WHITE, fg=MUTED,
                 font=("Segoe UI", 8)).pack(anchor="w")
        return box

    def page_dashboard(self):
        self.page_header("Dashboard", "Ringkasan aktivitas dan kondisi persediaan apotek.")
        body = self.content()
        with db_connect() as con:
            meds = con.execute("SELECT COUNT(*) FROM medicines").fetchone()[0]
            stock = con.execute("SELECT COALESCE(SUM(stock),0) FROM medicines").fetchone()[0]
            sales = con.execute("SELECT COUNT(*) FROM sales WHERE date(created_at)=date('now','localtime')").fetchone()[0]
            revenue = con.execute("SELECT COALESCE(SUM(total),0) FROM sales WHERE date(created_at)=date('now','localtime')").fetchone()[0]
            low = con.execute("SELECT * FROM medicines WHERE stock<=min_stock ORDER BY stock ASC LIMIT 8").fetchall()
            recent = con.execute("""SELECT invoice,customer_name,total,created_at FROM sales
                                  ORDER BY id DESC LIMIT 7""").fetchall()
        stats = tk.Frame(body, bg=BG)
        stats.pack(fill="x")
        for i in range(4):
            stats.grid_columnconfigure(i, weight=1)
        cards = [
            ("Jenis Obat", str(meds), "Item dalam katalog", TEAL),
            ("Total Persediaan", str(stock), "Satuan seluruh item", "#5486C7"),
            ("Transaksi Hari Ini", str(sales), "Transaksi tercatat", ORANGE),
            ("Penjualan Hari Ini", rupiah(revenue), "Termasuk pajak", GREEN),
        ]
        for i, data in enumerate(cards):
            self.card(stats, *data).grid(row=0, column=i, sticky="nsew", padx=(0 if i == 0 else 10, 0))
        lower = tk.Frame(body, bg=BG)
        lower.pack(fill="both", expand=True, pady=(22, 0))
        left = tk.Frame(lower, bg=WHITE, padx=18, pady=16,
                        highlightbackground=BORDER, highlightthickness=1)
        left.pack(side="left", fill="both", expand=True, padx=(0, 10))
        right = tk.Frame(lower, bg=WHITE, padx=18, pady=16,
                         highlightbackground=BORDER, highlightthickness=1)
        right.pack(side="left", fill="both", expand=True, padx=(10, 0))
        tk.Label(left, text="Perlu Perhatian • Stok Menipis", bg=WHITE,
                 fg=NAVY, font=("Segoe UI", 11, "bold")).pack(anchor="w", pady=(0, 12))
        cols = ("code","name","stock","min_stock")
        tree = ttk.Treeview(left, columns=cols, show="headings", height=9)
        for c, label, width in [("code","Kode",90),("name","Nama Obat",220),
                                ("stock","Stok",70),("min_stock","Minimal",75)]:
            tree.heading(c, text=label); tree.column(c, width=width, anchor="w" if c=="name" else "center")
        tree.pack(fill="both", expand=True)
        for r in low:
            tree.insert("", "end", values=(r["code"],r["name"],r["stock"],r["min_stock"]))
        tk.Label(right, text="Transaksi Terbaru", bg=WHITE,
                 fg=NAVY, font=("Segoe UI", 11, "bold")).pack(anchor="w", pady=(0, 12))
        recent_tree = ttk.Treeview(right, columns=("invoice","customer","total","date"),
                                   show="headings", height=9)
        for c, label, width in [("invoice","Invoice",125),("customer","Pelanggan",120),
                                ("total","Total",115),("date","Tanggal",130)]:
            recent_tree.heading(c, text=label); recent_tree.column(c, width=width, anchor="w")
        recent_tree.pack(fill="both", expand=True)
        for r in recent:
            recent_tree.insert("", "end", values=(r["invoice"],r["customer_name"],
                rupiah(r["total"]),r["created_at"][:16]))
        tk.Label(body, text="Catatan: aplikasi ini merupakan prototipe pembelajaran, bukan sistem pelayanan klinis.",
                 bg=BG, fg=MUTED, font=("Segoe UI", 8)).pack(anchor="w", pady=(12,0))

    def make_tree(self, parent, columns, headings, widths=None, height=12):
        wrap = tk.Frame(parent, bg=WHITE)
        wrap.pack(fill="both", expand=True)
        tree = ttk.Treeview(wrap, columns=columns, show="headings", height=height)
        for i, c in enumerate(columns):
            tree.heading(c, text=headings[i])
            tree.column(c, width=(widths[i] if widths else 120),
                        anchor="w" if i in (1,) else "center")
        sy = ttk.Scrollbar(wrap, orient="vertical", command=tree.yview)
        sx = ttk.Scrollbar(wrap, orient="horizontal", command=tree.xview)
        tree.configure(yscrollcommand=sy.set, xscrollcommand=sx.set)
        tree.grid(row=0,column=0,sticky="nsew"); sy.grid(row=0,column=1,sticky="ns")
        sx.grid(row=1,column=0,sticky="ew")
        wrap.grid_rowconfigure(0,weight=1); wrap.grid_columnconfigure(0,weight=1)
        return tree

    def action_button(self, parent, text, command, color=TEAL, fg=WHITE):
        return tk.Button(parent, text=text, command=command, bg=color, fg=fg,
                         activebackground=color, activeforeground=fg,
                         relief="flat", bd=0, padx=14, pady=9,
                         font=("Segoe UI", 9, "bold"), cursor="hand2")

    def page_medicines(self):
        self.page_header("Data Obat", "Kelola katalog obat, harga, kategori, stok, dan tanggal kedaluwarsa.")
        body = self.content()
        top = tk.Frame(body, bg=BG); top.pack(fill="x", pady=(0,12))
        self.med_search = tk.StringVar()
        ttk.Entry(top, textvariable=self.med_search, width=32).pack(side="left", ipady=4)
        self.med_search.trace_add("write", lambda *_: self.refresh_medicines())
        self.action_button(top, "+ Tambah Obat", self.medicine_form).pack(side="right")
        self.action_button(top, "Edit Terpilih", self.edit_medicine, "#5486C7").pack(side="right", padx=8)
        self.action_button(top, "Hapus Terpilih", self.delete_medicine, RED).pack(side="right", padx=8)
        self.med_tree = self.make_tree(body,
            ("id","code","name","category","unit","price","stock","min_stock","expiry","rx"),
            ("ID","Kode","Nama Obat","Kategori","Satuan","Harga","Stok","Min. Stok","Kedaluwarsa","Resep"),
            (45,85,190,115,70,100,65,75,100,65), 15)
        self.refresh_medicines()

    def refresh_medicines(self):
        if not hasattr(self, "med_tree") or not self.med_tree.winfo_exists(): return
        for x in self.med_tree.get_children(): self.med_tree.delete(x)
        q = self.med_search.get().strip() if hasattr(self,"med_search") else ""
        with db_connect() as con:
            rows = con.execute("""SELECT * FROM medicines WHERE code LIKE ? OR name LIKE ?
                               ORDER BY name""", (f"%{q}%",f"%{q}%")).fetchall()
        for r in rows:
            self.med_tree.insert("", "end", values=(r["id"],r["code"],r["name"],r["category"],
                r["unit"],rupiah(r["price"]),r["stock"],r["min_stock"],r["expiry"],
                "Ya" if r["prescription_required"] else "Tidak"))

    def medicine_form(self, med=None):
        win = tk.Toplevel(self.root); win.title("Form Data Obat"); win.geometry("480x620")
        win.configure(bg=WHITE); win.transient(self.root); win.grab_set()
        fields = {}
        labels = [("Kode Obat","code"),("Nama Obat","name"),("Kategori","category"),
                  ("Satuan","unit"),("Harga Jual","price"),("Stok Awal","stock"),
                  ("Minimal Stok","min_stock"),("Tanggal Kedaluwarsa (YYYY-MM-DD)","expiry")]
        tk.Label(win,text="Informasi Obat",font=("Segoe UI",17,"bold"),bg=WHITE,fg=NAVY).pack(anchor="w",padx=28,pady=(24,16))
        form = tk.Frame(win,bg=WHITE); form.pack(fill="both",expand=True,padx=28)
        for label,key in labels:
            tk.Label(form,text=label,bg=WHITE,fg=TEXT,font=("Segoe UI",9,"bold")).pack(anchor="w",pady=(7,3))
            e=ttk.Entry(form); e.pack(fill="x",ipady=4); fields[key]=e
            if med: e.insert(0,str(med[key] if med[key] is not None else ""))
        tk.Label(form,text="Kategori resep",bg=WHITE,fg=TEXT,font=("Segoe UI",9,"bold")).pack(anchor="w",pady=(10,3))
        rx = tk.StringVar(value="Ya" if med and med["prescription_required"] else "Tidak")
        ttk.Combobox(form,textvariable=rx,values=["Tidak","Ya"],state="readonly").pack(fill="x",ipady=3)
        def save():
            try:
                vals={k:fields[k].get().strip() for _,k in labels}
                if not vals["code"] or not vals["name"]: raise ValueError("Kode dan nama obat wajib diisi.")
                price=float(vals["price"]); stock=int(vals["stock"]); minimum=int(vals["min_stock"])
                if price<0 or stock<0 or minimum<0: raise ValueError("Harga dan stok tidak boleh negatif.")
                if vals["expiry"]:
                    datetime.strptime(vals["expiry"],"%Y-%m-%d")
                with db_connect() as con:
                    if med:
                        old=con.execute("SELECT stock FROM medicines WHERE id=?",(med["id"],)).fetchone()
                        con.execute("""UPDATE medicines SET code=?,name=?,category=?,unit=?,price=?,
                            stock=?,min_stock=?,expiry=?,prescription_required=? WHERE id=?""",
                            (vals["code"],vals["name"],vals["category"],vals["unit"],price,stock,minimum,
                             vals["expiry"],1 if rx.get()=="Ya" else 0,med["id"]))
                        delta=stock-old["stock"]
                        if delta:
                            con.execute("""INSERT INTO stock_logs(medicine_id,movement,qty,note,created_at,user_name)
                                VALUES(?,?,?,?,?,?)""",(med["id"],"Penyesuaian",abs(delta),"Penyesuaian dari form data obat",datetime.now().strftime("%Y-%m-%d %H:%M:%S"),self.user["full_name"]))
                    else:
                        cur=con.execute("""INSERT INTO medicines(code,name,category,unit,price,stock,min_stock,expiry,prescription_required)
                            VALUES(?,?,?,?,?,?,?,?,?)""",(vals["code"],vals["name"],vals["category"],vals["unit"],price,stock,minimum,vals["expiry"],1 if rx.get()=="Ya" else 0))
                        if stock:
                            con.execute("""INSERT INTO stock_logs(medicine_id,movement,qty,note,created_at,user_name)
                                VALUES(?,?,?,?,?,?)""",(cur.lastrowid,"Masuk",stock,"Stok awal",datetime.now().strftime("%Y-%m-%d %H:%M:%S"),self.user["full_name"]))
                win.destroy(); self.refresh_medicines()
            except sqlite3.IntegrityError:
                messagebox.showerror("Gagal","Kode obat sudah digunakan.",parent=win)
            except Exception as e:
                messagebox.showerror("Data tidak valid",str(e),parent=win)
        self.action_button(win,"SIMPAN DATA",save).pack(fill="x",padx=28,pady=22)

    def selected_med(self):
        sel=self.med_tree.selection()
        if not sel: return None
        return self.med_tree.item(sel[0],"values")

    def edit_medicine(self):
        vals=self.selected_med()
        if not vals: messagebox.showwarning("Pilih data","Pilih obat yang ingin diedit."); return
        with db_connect() as con: med=con.execute("SELECT * FROM medicines WHERE id=?",(vals[0],)).fetchone()
        self.medicine_form(med)

    def delete_medicine(self):
        vals=self.selected_med()
        if not vals: messagebox.showwarning("Pilih data","Pilih obat yang ingin dihapus."); return
        if not messagebox.askyesno("Konfirmasi","Hapus data obat terpilih?"): return
        try:
            with db_connect() as con: con.execute("DELETE FROM medicines WHERE id=?",(vals[0],))
            self.refresh_medicines()
        except sqlite3.IntegrityError:
            messagebox.showerror("Tidak dapat dihapus","Obat sudah tercatat pada transaksi atau resep. Nonaktifkan secara manual dengan tidak menggunakannya lagi.")

    def page_pos(self):
        self.page_header("Kasir / Penjualan", "Pilih obat, tambahkan ke keranjang, lalu lakukan pembayaran.")
        body = self.content()

        # Area kasir dibuat dapat di-scroll secara vertikal agar tombol pembayaran
        # tetap bisa dijangkau pada layar laptop yang lebih pendek.
        scroll_wrap = tk.Frame(body, bg=BG)
        scroll_wrap.pack(fill="both", expand=True)
        pos_canvas = tk.Canvas(scroll_wrap, bg=BG, highlightthickness=0)
        pos_scroll = ttk.Scrollbar(scroll_wrap, orient="vertical", command=pos_canvas.yview)
        pos_canvas.configure(yscrollcommand=pos_scroll.set)
        pos_scroll.pack(side="right", fill="y")
        pos_canvas.pack(side="left", fill="both", expand=True)
        pos_inner = tk.Frame(pos_canvas, bg=BG)
        pos_window = pos_canvas.create_window((0, 0), window=pos_inner, anchor="nw")
        pos_inner.bind("<Configure>", lambda e: pos_canvas.configure(
            scrollregion=pos_canvas.bbox("all")))
        pos_canvas.bind("<Configure>", lambda e: pos_canvas.itemconfigure(
            pos_window, width=e.width))
        def pos_wheel(event):
            pos_canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
        def pos_enter(event):
            pos_canvas.bind_all("<MouseWheel>", pos_wheel)
        def pos_leave(event):
            pos_canvas.unbind_all("<MouseWheel>")
        pos_canvas.bind("<Enter>", pos_enter)
        pos_canvas.bind("<Leave>", pos_leave)
        split = tk.Frame(pos_inner, bg=BG)
        split.pack(fill="both", expand=True, pady=(0, 12))

        left = tk.Frame(split, bg=WHITE, padx=16, pady=14,
                        highlightbackground=BORDER, highlightthickness=1)
        left.pack(side="left", fill="both", expand=True, padx=(0, 9))
        right = tk.Frame(split, bg=WHITE, padx=16, pady=14,
                         highlightbackground=BORDER, highlightthickness=1)
        right.pack(side="left", fill="both", expand=True, padx=(9, 0))

        # PANEL KIRI: katalog obat dan tombol tambah selalu terlihat.
        tk.Label(left, text="Pilih Obat", bg=WHITE, fg=NAVY,
                 font=("Segoe UI", 12, "bold")).pack(anchor="w")
        searchrow = tk.Frame(left, bg=WHITE)
        searchrow.pack(fill="x", pady=(9, 7))
        self.pos_search = tk.StringVar()
        ent = ttk.Entry(searchrow, textvariable=self.pos_search)
        ent.pack(side="left", fill="x", expand=True, ipady=5)
        ent.insert(0, "")
        self.pos_search.trace_add("write", lambda *_: self.refresh_pos_meds())

        self.pos_tree = self.make_tree(
            left, ("id", "name", "price", "stock", "rx"),
            ("ID", "Nama Obat", "Harga", "Stok", "Resep"),
            (42, 190, 92, 55, 55), 7
        )
        self.pos_tree.bind("<Double-1>", lambda e: self.add_to_cart())

        addrow = tk.Frame(left, bg=WHITE)
        addrow.pack(fill="x", pady=(10, 0))
        tk.Label(addrow, text="Jumlah:", bg=WHITE, fg=TEXT,
                 font=("Segoe UI", 9, "bold")).pack(side="left")
        self.pos_qty = ttk.Entry(addrow, width=7)
        self.pos_qty.insert(0, "1")
        self.pos_qty.pack(side="left", padx=(7, 10), ipady=4)
        self.action_button(addrow, "+ TAMBAH KE KERANJANG",
                           self.add_to_cart).pack(side="left", fill="x", expand=True)

        tk.Label(left, text="Tips: pilih satu obat pada tabel, tentukan jumlah, lalu tekan TAMBAH.",
                 bg=WHITE, fg=MUTED, font=("Segoe UI", 8),
                 wraplength=430, justify="left").pack(anchor="w", pady=(8, 0))

        # PANEL KANAN: keranjang dibuat lebih pendek agar pembayaran tidak tersembunyi.
        tk.Label(right, text="Keranjang Transaksi", bg=WHITE, fg=NAVY,
                 font=("Segoe UI", 12, "bold")).pack(anchor="w")
        self.cart_tree = self.make_tree(
            right, ("name", "qty", "price", "total"),
            ("Nama Obat", "Qty", "Harga", "Subtotal"),
            (155, 45, 85, 95), 5
        )
        cart_actions = tk.Frame(right, bg=WHITE)
        cart_actions.pack(fill="x", pady=(5, 7))
        self.action_button(cart_actions, "Hapus Item Terpilih",
                           self.remove_cart_item, "#C87568").pack(side="left")

        customerrow = tk.Frame(right, bg=WHITE)
        customerrow.pack(fill="x", pady=(5, 4))
        tk.Label(customerrow, text="Nama Pelanggan", bg=WHITE,
                 fg=TEXT, font=("Segoe UI", 9)).pack(side="left")
        self.pos_customer = ttk.Entry(customerrow)
        self.pos_customer.insert(0, "Umum")
        self.pos_customer.pack(side="right", fill="x", expand=True,
                               padx=(10, 0), ipady=4)

        self.pos_rx_label = tk.Label(right, text="Sumber resep: Tidak ada",
                                     bg=WHITE, fg=MUTED, font=("Segoe UI", 8))
        self.pos_rx_label.pack(anchor="w", pady=(3, 5))
        self.pos_sub = tk.Label(right, text="Subtotal: Rp 0", bg=WHITE,
                                fg=TEXT, font=("Segoe UI", 9))
        self.pos_sub.pack(anchor="e", pady=1)
        self.pos_tax = tk.Label(right, text="Pajak 5%: Rp 0", bg=WHITE,
                                fg=TEXT, font=("Segoe UI", 9))
        self.pos_tax.pack(anchor="e", pady=1)
        self.pos_total = tk.Label(right, text="TOTAL: Rp 0", bg=WHITE,
                                  fg=NAVY, font=("Segoe UI", 15, "bold"))
        self.pos_total.pack(anchor="e", pady=(3, 7))

        payrow = tk.Frame(right, bg=WHITE)
        payrow.pack(fill="x")
        tk.Label(payrow, text="Uang Dibayar", bg=WHITE, fg=TEXT,
                 font=("Segoe UI", 9, "bold")).pack(side="left")
        self.pos_paid = ttk.Entry(payrow)
        self.pos_paid.pack(side="right", fill="x", expand=True,
                           padx=(10, 0), ipady=5)

        self.action_button(right, "PROSES PEMBAYARAN",
                           self.checkout, GREEN).pack(fill="x", pady=(10, 6))
        self.action_button(right, "Kosongkan Keranjang",
                           self.clear_cart, "#C87568").pack(fill="x")

        self.refresh_pos_meds()
        self.refresh_cart()

    def remove_cart_item(self):
        if not self.cart_tree.selection():
            messagebox.showwarning("Pilih item", "Pilih obat di keranjang yang ingin dihapus.")
            return
        selected = self.cart_tree.item(self.cart_tree.selection()[0], "values")
        name = selected[0]
        self.cart = [item for item in self.cart if item["name"] != name]
        if not self.cart:
            self.cart_prescription_id = None
        self.refresh_cart()

    def refresh_pos_meds(self):
        if not hasattr(self,"pos_tree") or not self.pos_tree.winfo_exists(): return
        for x in self.pos_tree.get_children(): self.pos_tree.delete(x)
        q=self.pos_search.get().strip()
        with db_connect() as con:
            rows=con.execute("SELECT * FROM medicines WHERE name LIKE ? OR code LIKE ? ORDER BY name",
                             (f"%{q}%",f"%{q}%")).fetchall()
        for r in rows:
            self.pos_tree.insert("","end",values=(r["id"],r["name"],rupiah(r["price"]),r["stock"],
                "Ya" if r["prescription_required"] else "Tidak"))

    def add_to_cart(self):
        sel=self.pos_tree.selection()
        if not sel: messagebox.showwarning("Pilih obat","Pilih obat terlebih dahulu."); return
        vals=self.pos_tree.item(sel[0],"values")
        try: qty=int(self.pos_qty.get())
        except: messagebox.showerror("Jumlah tidak valid","Jumlah harus berupa angka bulat."); return
        if qty<=0: messagebox.showerror("Jumlah tidak valid","Jumlah harus lebih dari nol."); return
        with db_connect() as con: med=con.execute("SELECT * FROM medicines WHERE id=?",(vals[0],)).fetchone()
        if not med or qty>med["stock"]:
            messagebox.showerror("Stok tidak cukup","Jumlah melebihi stok yang tersedia."); return
        if med["prescription_required"]:
            messagebox.showwarning("Perlu resep dokter","Obat ini hanya dapat dimasukkan melalui resep yang sudah disetujui apoteker."); return
        existing=next((x for x in self.cart if x["id"]==med["id"]),None)
        newqty=qty+(existing["qty"] if existing else 0)
        if newqty>med["stock"]:
            messagebox.showerror("Stok tidak cukup","Total jumlah di keranjang melebihi stok."); return
        if existing: existing["qty"]=newqty
        else: self.cart.append({"id":med["id"],"name":med["name"],"qty":qty,"price":med["price"],"usage":""})
        self.refresh_cart()

    def refresh_cart(self):
        if not hasattr(self,"cart_tree") or not self.cart_tree.winfo_exists(): return
        for x in self.cart_tree.get_children(): self.cart_tree.delete(x)
        subtotal=sum(x["qty"]*x["price"] for x in self.cart)
        for x in self.cart:
            self.cart_tree.insert("","end",values=(x["name"],x["qty"],rupiah(x["price"]),rupiah(x["qty"]*x["price"])))
        tax=round(subtotal*TAX_RATE); total=subtotal+tax
        self.pos_sub.configure(text=f"Subtotal: {rupiah(subtotal)}")
        self.pos_tax.configure(text=f"Pajak 5%: {rupiah(tax)}")
        self.pos_total.configure(text=f"TOTAL: {rupiah(total)}")
        self.pos_rx_label.configure(text=f"Sumber resep: {self.cart_prescription_id or 'Tidak ada'}")

    def clear_cart(self):
        self.cart=[]; self.cart_prescription_id=None
        if hasattr(self,"pos_paid"): self.pos_paid.delete(0,"end")
        self.refresh_cart()

    def checkout(self):
        if not self.cart: messagebox.showwarning("Keranjang kosong","Tambahkan obat terlebih dahulu."); return
        subtotal=sum(x["qty"]*x["price"] for x in self.cart)
        tax=round(subtotal*TAX_RATE); total=subtotal+tax
        try: paid=float(self.pos_paid.get().replace(".","").replace(",",""))
        except: messagebox.showerror("Pembayaran","Masukkan nominal pembayaran berupa angka."); return
        if paid<total: messagebox.showerror("Pembayaran kurang",f"Total pembayaran adalah {rupiah(total)}."); return
        invoice="INV-"+datetime.now().strftime("%Y%m%d-%H%M%S")
        created=datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        customer=self.pos_customer.get().strip() or "Umum"
        try:
            with db_connect() as con:
                for item in self.cart:
                    row=con.execute("SELECT stock FROM medicines WHERE id=?",(item["id"],)).fetchone()
                    if not row or row["stock"]<item["qty"]:
                        raise ValueError(f"Stok {item['name']} berubah atau tidak mencukupi.")
                cur=con.execute("""INSERT INTO sales(invoice,customer_name,prescription_id,subtotal,tax,total,paid,change_amount,cashier,created_at)
                    VALUES(?,?,?,?,?,?,?,?,?,?)""",(invoice,customer,self.cart_prescription_id,subtotal,tax,total,paid,paid-total,self.user["full_name"],created))
                sale_id=cur.lastrowid
                for item in self.cart:
                    con.execute("UPDATE medicines SET stock=stock-? WHERE id=?",(item["qty"],item["id"]))
                    con.execute("""INSERT INTO sale_items(sale_id,medicine_id,medicine_name,qty,price,total)
                        VALUES(?,?,?,?,?,?)""",(sale_id,item["id"],item["name"],item["qty"],item["price"],item["qty"]*item["price"]))
                    con.execute("""INSERT INTO stock_logs(medicine_id,movement,qty,note,created_at,user_name)
                        VALUES(?,?,?,?,?,?)""",(item["id"],"Keluar",item["qty"],f"Penjualan {invoice}",created,self.user["full_name"]))
                if self.cart_prescription_id:
                    con.execute("UPDATE prescriptions SET status='Selesai' WHERE id=?",(self.cart_prescription_id,))
            items=[dict(x) for x in self.cart]
            rxid=self.cart_prescription_id
            self.clear_cart()
            self.pos_customer.delete(0,"end"); self.pos_customer.insert(0,"Umum")
            self.show_receipt(invoice,customer,items,subtotal,tax,total,paid,paid-total,created,rxid)
            self.refresh_pos_meds()
        except Exception as e:
            messagebox.showerror("Transaksi gagal",str(e))

    def show_receipt(self,invoice,customer,items,subtotal,tax,total,paid,change,created,rxid=None):
        win=tk.Toplevel(self.root)
        win.title("Struk Pembayaran")
        win.geometry("560x760")
        win.minsize(440,560)
        win.configure(bg=BG)
        win.transient(self.root)

        top=tk.Frame(win,bg=BG)
        top.pack(fill="x",pady=(12,8))
        tk.Label(top,text="TRANSAKSI BERHASIL",bg=BG,fg=GREEN,
                 font=("Segoe UI",11,"bold")).pack()

        # Canvas hanya untuk kertas struk; tombol berada di panel terpisah di bawahnya.
        content=tk.Frame(win,bg=BG)
        content.pack(fill="both",expand=True,padx=14,pady=(0,4))
        canvas=tk.Canvas(content,bg=BG,highlightthickness=0)
        sb=ttk.Scrollbar(content,orient="vertical",command=canvas.yview)
        canvas.configure(yscrollcommand=sb.set)
        sb.pack(side="right",fill="y")
        canvas.pack(side="left",fill="both",expand=True)

        paper=tk.Frame(canvas,bg=WHITE,padx=30,pady=25,
                       highlightbackground=BORDER,highlightthickness=1)
        wid=canvas.create_window((0,0),window=paper,anchor="n",width=460)
        paper.bind("<Configure>",lambda e:canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.bind("<Configure>",lambda e:canvas.itemconfigure(wid,width=max(300,min(e.width-18,470))))

        def wheel(e):
            canvas.yview_scroll(int(-1*(e.delta/120)),"units")
        canvas.bind("<Enter>",lambda e:canvas.bind_all("<MouseWheel>",wheel))
        canvas.bind("<Leave>",lambda e:canvas.unbind_all("<MouseWheel>"))

        tk.Label(paper,text="✚ SEHATIA APOTEK",bg=WHITE,fg=NAVY,
                 font=("Segoe UI",18,"bold")).pack()
        tk.Label(paper,text="Melayani dengan sepenuh hati",bg=WHITE,fg=MUTED,
                 font=("Segoe UI",9)).pack(pady=(3,13))
        tk.Frame(paper,bg=BORDER,height=1).pack(fill="x",pady=6)

        for line in [f"No. Invoice : {invoice}",f"Tanggal    : {created}",
                     f"Pelanggan  : {customer}",f"Kasir      : {self.user['full_name']}"]:
            tk.Label(paper,text=line,bg=WHITE,fg=TEXT,font=("Consolas",9),
                     anchor="w").pack(fill="x",pady=3)

        if rxid:
            with db_connect() as con:
                rx=con.execute("SELECT prescription_no,doctor_name,patient_name FROM prescriptions WHERE id=?",(rxid,)).fetchone()
            if rx:
                for line in [f"Resep      : {rx['prescription_no']}",
                             f"Dokter     : {rx['doctor_name']}",
                             f"Pasien     : {rx['patient_name']}"]:
                    tk.Label(paper,text=line,bg=WHITE,fg=TEXT,font=("Consolas",9),
                             anchor="w").pack(fill="x",pady=2)

        tk.Frame(paper,bg=BORDER,height=1).pack(fill="x",pady=9)
        for item in items:
            tk.Label(paper,text=item["name"],bg=WHITE,fg=TEXT,
                     font=("Consolas",10,"bold"),anchor="w",
                     wraplength=390,justify="left").pack(fill="x",pady=(2,1))
            tk.Label(paper,text=f"{item['qty']} x {rupiah(item['price'])} = {rupiah(item['qty']*item['price'])}",
                     bg=WHITE,fg=TEXT,font=("Consolas",9),anchor="w",
                     wraplength=390,justify="left").pack(fill="x",pady=(0,7))
            if item.get("usage"):
                tk.Label(paper,text=f"Aturan pakai: {item['usage']}",bg=WHITE,fg=MUTED,
                         font=("Segoe UI",8),anchor="w",wraplength=390,
                         justify="left").pack(fill="x",pady=(0,5))

        tk.Frame(paper,bg=BORDER,height=1).pack(fill="x",pady=9)
        for label,val,bold in [("Subtotal",subtotal,False),("Pajak 5%",tax,False),
                               ("TOTAL",total,True),("Tunai",paid,False),("Kembalian",change,True)]:
            tk.Label(paper,text=f"{label:<12} {rupiah(val):>18}",bg=WHITE,
                     fg=NAVY if bold else TEXT,
                     font=("Consolas",10,"bold" if bold else "normal"),
                     anchor="e").pack(fill="x",pady=3)

        tk.Frame(paper,bg=BORDER,height=1).pack(fill="x",pady=10)
        tk.Label(paper,
                 text="Terima kasih sudah berbelanja di SEHATIA!\nSemoga harimu sehat, lancar, dan penuh hal baik.\nJangan lupa jaga kesehatan dan simpan struk ini ya. ✦",
                 bg=WHITE,fg=TEXT,font=("Segoe UI",9),justify="center",
                 wraplength=390).pack(fill="x",pady=(5,12))
        tk.Label(paper,text="✦  SEMOGA SEHAT SELALU  ✦",bg=WHITE,fg=TEAL,
                 font=("Segoe UI",9,"bold")).pack(pady=(0,5))

        def save_txt():
            filename=filedialog.asksaveasfilename(defaultextension=".txt",
                filetypes=[("Text file","*.txt")],initialfile=f"{invoice}.txt")
            if not filename:return
            lines=["SEHATIA APOTEK",f"Invoice: {invoice}",f"Tanggal: {created}",
                   f"Pelanggan: {customer}",f"Kasir: {self.user['full_name']}","-"*38]
            for it in items:
                lines += [it["name"],f"{it['qty']} x {rupiah(it['price'])} = {rupiah(it['qty']*it['price'])}"]
            lines += ["-"*38,f"Subtotal: {rupiah(subtotal)}",f"Pajak 5%: {rupiah(tax)}",
                      f"TOTAL: {rupiah(total)}",f"Tunai: {rupiah(paid)}",
                      f"Kembalian: {rupiah(change)}","",
                      "Terima kasih sudah berbelanja di SEHATIA!",
                      "Semoga harimu sehat, lancar, dan penuh hal baik."]
            Path(filename).write_text("\n".join(lines),encoding="utf-8")
            messagebox.showinfo("Struk disimpan","Struk berhasil disimpan sebagai file teks.",parent=win)

        buttons=tk.Frame(win,bg=BG)
        buttons.pack(fill="x",padx=18,pady=(5,12))
        self.action_button(buttons,"TUTUP",win.destroy,"#E7DECE",TEXT).pack(
            side="left",fill="x",expand=True,padx=(0,5))
        self.action_button(buttons,"SIMPAN STRUK (.TXT)",save_txt,GREEN).pack(
            side="left",fill="x",expand=True,padx=(5,0))
        win.protocol("WM_DELETE_WINDOW",lambda:(canvas.unbind_all("<MouseWheel>"),win.destroy()))

    def page_prescriptions(self):
        self.page_header("Resep Dokter", "Input resep secara manual dengan mengetik data dan obat; tidak perlu unggah foto atau file.")
        body=self.content()
        toolbar=tk.Frame(body,bg=BG); toolbar.pack(fill="x",pady=(0,12))
        self.action_button(toolbar,"+ Input Resep Baru",self.prescription_form).pack(side="left")
        self.action_button(toolbar,"Lihat Detail",self.view_prescription,"#5486C7").pack(side="left",padx=8)
        self.action_button(toolbar,"Setujui Resep",lambda:self.review_prescription(True),GREEN).pack(side="left")
        self.action_button(toolbar,"Tolak Resep",lambda:self.review_prescription(False),RED).pack(side="left",padx=8)
        self.action_button(toolbar,"Buat Transaksi dari Resep",self.use_prescription,"#6C78C8").pack(side="right")
        self.rx_tree=self.make_tree(body,("id","no","patient","doctor","date","status","checker"),
            ("ID","No. Resep","Nama Pasien","Nama Dokter","Tanggal","Status","Pemeriksa"),
            (45,130,160,150,100,160,130),15)
        self.refresh_prescriptions()

    def refresh_prescriptions(self):
        if not hasattr(self,"rx_tree") or not self.rx_tree.winfo_exists():return
        for x in self.rx_tree.get_children():self.rx_tree.delete(x)
        with db_connect() as con: rows=con.execute("SELECT * FROM prescriptions ORDER BY id DESC").fetchall()
        for r in rows:self.rx_tree.insert("","end",values=(r["id"],r["prescription_no"],r["patient_name"],r["doctor_name"],r["prescription_date"],r["status"],r["checked_by"]))

    def prescription_form(self):
        win=tk.Toplevel(self.root);win.title("Input Resep Dokter");win.geometry("760x700");win.configure(bg=WHITE);win.transient(self.root);win.grab_set()
        tk.Label(win,text="Input Resep Dokter",bg=WHITE,fg=NAVY,font=("Segoe UI",18,"bold")).pack(anchor="w",padx=25,pady=(20,3))
        tk.Label(win,text="Ketik informasi sesuai resep tertulis. Tidak ada unggah foto atau file.",bg=WHITE,fg=MUTED,font=("Segoe UI",9)).pack(anchor="w",padx=25,pady=(0,14))
        outer=tk.Frame(win,bg=WHITE);outer.pack(fill="both",expand=True,padx=25)
        fields={}
        for label,key,default in [("Nomor Resep","no",""),("Nama Pasien","patient",""),("Nama Dokter","doctor",""),("Tanggal Resep (YYYY-MM-DD)","date",today())]:
            tk.Label(outer,text=label,bg=WHITE,fg=TEXT,font=("Segoe UI",9,"bold")).pack(anchor="w",pady=(5,2))
            e=ttk.Entry(outer);e.pack(fill="x",ipady=4);e.insert(0,default);fields[key]=e
        tk.Label(outer,text="Catatan Dokter (opsional)",bg=WHITE,fg=TEXT,font=("Segoe UI",9,"bold")).pack(anchor="w",pady=(8,2))
        notes=tk.Text(outer,height=3,font=("Segoe UI",9),relief="solid",bd=1);notes.pack(fill="x")
        tk.Label(outer,text="Daftar Obat dalam Resep",bg=WHITE,fg=NAVY,font=("Segoe UI",11,"bold")).pack(anchor="w",pady=(12,6))
        with db_connect() as con: meds=con.execute("SELECT * FROM medicines ORDER BY name").fetchall()
        med_options=[f"{m['id']} | {m['name']} | stok {m['stock']}" for m in meds]
        med_by_id={m["id"]:m for m in meds}
        medvar=tk.StringVar()
        ttk.Combobox(outer,textvariable=medvar,values=med_options,state="readonly").pack(fill="x",ipady=3)
        row=tk.Frame(outer,bg=WHITE);row.pack(fill="x",pady=7)
        tk.Label(row,text="Jumlah",bg=WHITE).pack(side="left")
        qty=ttk.Entry(row,width=8);qty.insert(0,"1");qty.pack(side="left",padx=7)
        tk.Label(row,text="Aturan pakai (ketik persis dari resep)",bg=WHITE).pack(side="left",padx=(18,5))
        usage=ttk.Entry(row);usage.pack(side="left",fill="x",expand=True,ipady=3)
        items=[]
        itemtree=self.make_tree(outer,("medicine","qty","usage"),("Nama Obat","Jumlah","Aturan Pakai"),(230,70,300),5)
        def add_item():
            if not medvar.get():messagebox.showwarning("Pilih obat","Pilih obat dari katalog.",parent=win);return
            try:q=int(qty.get())
            except:messagebox.showerror("Jumlah","Jumlah harus berupa angka bulat.",parent=win);return
            if q<=0:messagebox.showerror("Jumlah","Jumlah harus lebih dari nol.",parent=win);return
            mid=int(medvar.get().split("|")[0])
            m=med_by_id[mid]
            if any(x["medicine_id"]==mid for x in items):
                messagebox.showwarning("Duplikat","Obat sudah ada dalam daftar resep.",parent=win);return
            items.append({"medicine_id":mid,"qty":q,"usage":usage.get().strip(),"name":m["name"]})
            itemtree.insert("","end",values=(m["name"],q,usage.get().strip()))
            qty.delete(0,"end");qty.insert(0,"1");usage.delete(0,"end")
        self.action_button(row,"Tambah",add_item).pack(side="right",padx=(8,0))
        def save_rx():
            try:
                no=fields["no"].get().strip();patient=fields["patient"].get().strip();doctor=fields["doctor"].get().strip();dt=fields["date"].get().strip()
                if not no or not patient or not doctor:raise ValueError("Nomor resep, nama pasien, dan nama dokter wajib diisi.")
                datetime.strptime(dt,"%Y-%m-%d")
                if not items:raise ValueError("Tambahkan minimal satu obat ke dalam resep.")
                with db_connect() as con:
                    cur=con.execute("""INSERT INTO prescriptions(prescription_no,patient_name,doctor_name,prescription_date,notes,status,created_at)
                        VALUES(?,?,?,?,?,'Menunggu Pemeriksaan',?)""",(no,patient,doctor,dt,notes.get("1.0","end").strip(),datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
                    rid=cur.lastrowid
                    for it in items:
                        con.execute("INSERT INTO prescription_items(prescription_id,medicine_id,qty,usage_text) VALUES(?,?,?,?)",
                                    (rid,it["medicine_id"],it["qty"],it["usage"]))
                win.destroy();self.refresh_prescriptions()
                messagebox.showinfo("Berhasil","Resep tersimpan dengan status Menunggu Pemeriksaan. Resep belum dapat diproses menjadi transaksi.")
            except sqlite3.IntegrityError:messagebox.showerror("Nomor resep duplikat","Nomor resep tersebut sudah pernah digunakan.",parent=win)
            except Exception as e:messagebox.showerror("Tidak dapat menyimpan",str(e),parent=win)
        self.action_button(win,"SIMPAN RESEP",save_rx).pack(fill="x",padx=25,pady=15)

    def selected_rx_id(self):
        sel=self.rx_tree.selection()
        if not sel:return None
        return int(self.rx_tree.item(sel[0],"values")[0])

    def view_prescription(self):
        rid=self.selected_rx_id()
        if not rid:messagebox.showwarning("Pilih resep","Pilih resep terlebih dahulu.");return
        with db_connect() as con:
            r=con.execute("SELECT * FROM prescriptions WHERE id=?",(rid,)).fetchone()
            items=con.execute("""SELECT pi.qty,pi.usage_text,m.name,m.unit FROM prescription_items pi
                JOIN medicines m ON m.id=pi.medicine_id WHERE pi.prescription_id=?""",(rid,)).fetchall()
        win=tk.Toplevel(self.root);win.title("Detail Resep");win.geometry("570x580");win.configure(bg=WHITE)
        tk.Label(win,text="DETAIL RESEP DOKTER",bg=WHITE,fg=NAVY,font=("Segoe UI",16,"bold")).pack(anchor="w",padx=24,pady=20)
        for label,val in [("Nomor Resep",r["prescription_no"]),("Nama Pasien",r["patient_name"]),("Dokter",r["doctor_name"]),("Tanggal",r["prescription_date"]),("Status",r["status"]),("Diperiksa oleh",r["checked_by"] or "-"),("Catatan",r["notes"] or "-")]:
            tk.Label(win,text=f"{label}: {val}",bg=WHITE,fg=TEXT,font=("Segoe UI",10),anchor="w").pack(fill="x",padx=25,pady=4)
        tk.Label(win,text="Daftar Obat",bg=WHITE,fg=NAVY,font=("Segoe UI",11,"bold")).pack(anchor="w",padx=25,pady=(15,5))
        for it in items:
            tk.Label(win,text=f"• {it['name']} — {it['qty']} {it['unit']} | Aturan pakai: {it['usage_text'] or '-'}",bg=WHITE,fg=TEXT,anchor="w",wraplength=510,justify="left").pack(fill="x",padx=28,pady=4)

    def review_prescription(self,approve):
        rid=self.selected_rx_id()
        if not rid:messagebox.showwarning("Pilih resep","Pilih resep terlebih dahulu.");return
        if self.user["role"] not in ("Admin","Apoteker"):
            messagebox.showerror("Akses ditolak","Hanya Admin atau akun Apoteker yang dapat memeriksa dan menyetujui resep.");return
        with db_connect() as con:
            r=con.execute("SELECT * FROM prescriptions WHERE id=?",(rid,)).fetchone()
            if not r: return
            if r["status"]!="Menunggu Pemeriksaan":
                messagebox.showinfo("Info","Resep ini sudah diperiksa atau diproses.");return
            items=con.execute("""SELECT pi.qty,m.name,m.stock,m.expiry FROM prescription_items pi
                JOIN medicines m ON m.id=pi.medicine_id WHERE pi.prescription_id=?""",(rid,)).fetchall()
        if approve:
            problems=[]
            for it in items:
                if it["qty"]>it["stock"]:problems.append(f"Stok {it['name']} tidak mencukupi.")
                if it["expiry"] and it["expiry"]<today():problems.append(f"{it['name']} sudah melewati tanggal kedaluwarsa.")
            if problems:
                messagebox.showerror("Pemeriksaan belum dapat disetujui","\n".join(problems));return
            msg=("Pastikan resep asli telah diverifikasi, identitas pasien dan instruksi dokter telah diperiksa, "
                 "serta apoteker yang bertanggung jawab menyatakan resep layak dilayani.\n\nSetujui resep ini?")
            if not messagebox.askyesno("Konfirmasi pemeriksaan",msg):return
            status="Disetujui"
        else:
            if not messagebox.askyesno("Tolak resep","Yakin menandai resep ini sebagai Ditolak?"):return
            status="Ditolak"
        with db_connect() as con:
            con.execute("UPDATE prescriptions SET status=?,checked_by=? WHERE id=?",
                        (status,self.user["full_name"],rid))
        self.refresh_prescriptions()

    def use_prescription(self):
        rid=self.selected_rx_id()
        if not rid:messagebox.showwarning("Pilih resep","Pilih resep yang akan diproses.");return
        with db_connect() as con:
            rx=con.execute("SELECT * FROM prescriptions WHERE id=?",(rid,)).fetchone()
            rows=con.execute("""SELECT pi.medicine_id,pi.qty,pi.usage_text,m.name,m.price,m.stock,m.prescription_required
                FROM prescription_items pi JOIN medicines m ON m.id=pi.medicine_id
                WHERE pi.prescription_id=?""",(rid,)).fetchall()
        if rx["status"]!="Disetujui":
            messagebox.showwarning("Resep belum disetujui","Resep hanya dapat diproses setelah disetujui oleh Admin/Apoteker.");return
        for r in rows:
            if r["qty"]>r["stock"]:
                messagebox.showerror("Stok tidak cukup",f"Stok {r['name']} tidak mencukupi.");return
        self.cart=[{"id":r["medicine_id"],"name":r["name"],"qty":r["qty"],"price":r["price"],"usage":r["usage_text"]} for r in rows]
        self.cart_prescription_id=rid
        self.show_page("Kasir / Penjualan")
        self.pos_customer.delete(0,"end");self.pos_customer.insert(0,rx["patient_name"])
        self.refresh_cart()
        messagebox.showinfo("Resep dimuat","Item resep sudah dimasukkan ke keranjang. Periksa kembali sebelum pembayaran.")

    def page_customers(self):
        self.page_header("Data Pelanggan", "Simpan data pelanggan untuk membantu pencatatan transaksi.")
        body=self.content()
        top=tk.Frame(body,bg=BG);top.pack(fill="x",pady=(0,12))
        self.action_button(top,"+ Tambah Pelanggan",self.customer_form).pack(side="left")
        self.action_button(top,"Edit Terpilih",self.edit_customer,"#5486C7").pack(side="left",padx=8)
        self.action_button(top,"Hapus Terpilih",self.delete_customer,RED).pack(side="left")
        self.customer_tree=self.make_tree(body,("id","name","phone","address"),("ID","Nama Pelanggan","No. Telepon","Alamat"),(60,200,150,400),15)
        self.refresh_customers()

    def refresh_customers(self):
        if not hasattr(self,"customer_tree") or not self.customer_tree.winfo_exists():return
        for x in self.customer_tree.get_children():self.customer_tree.delete(x)
        with db_connect() as con:rows=con.execute("SELECT * FROM customers ORDER BY name").fetchall()
        for r in rows:self.customer_tree.insert("","end",values=(r["id"],r["name"],r["phone"],r["address"]))

    def customer_form(self,row=None):
        win=tk.Toplevel(self.root);win.title("Data Pelanggan");win.geometry("430x390");win.configure(bg=WHITE);win.grab_set()
        fields={}
        for label,key in [("Nama","name"),("Nomor Telepon","phone"),("Alamat","address")]:
            tk.Label(win,text=label,bg=WHITE,fg=TEXT,font=("Segoe UI",9,"bold")).pack(anchor="w",padx=25,pady=(16,3))
            e=ttk.Entry(win);e.pack(fill="x",padx=25,ipady=4);fields[key]=e
            if row:e.insert(0,row[key] or "")
        def save():
            name=fields["name"].get().strip()
            if not name:messagebox.showerror("Validasi","Nama pelanggan wajib diisi.",parent=win);return
            with db_connect() as con:
                if row:con.execute("UPDATE customers SET name=?,phone=?,address=? WHERE id=?",(name,fields["phone"].get(),fields["address"].get(),row["id"]))
                else:con.execute("INSERT INTO customers(name,phone,address) VALUES(?,?,?)",(name,fields["phone"].get(),fields["address"].get()))
            win.destroy();self.refresh_customers()
        self.action_button(win,"SIMPAN",save).pack(fill="x",padx=25,pady=24)

    def selected_customer(self):
        sel=self.customer_tree.selection()
        return self.customer_tree.item(sel[0],"values") if sel else None

    def edit_customer(self):
        v=self.selected_customer()
        if not v:messagebox.showwarning("Pilih data","Pilih pelanggan.");return
        with db_connect() as con:r=con.execute("SELECT * FROM customers WHERE id=?",(v[0],)).fetchone()
        self.customer_form(r)

    def delete_customer(self):
        v=self.selected_customer()
        if not v:messagebox.showwarning("Pilih data","Pilih pelanggan.");return
        if messagebox.askyesno("Hapus","Hapus pelanggan terpilih?"):
            with db_connect() as con:con.execute("DELETE FROM customers WHERE id=?",(v[0],))
            self.refresh_customers()

    def page_stock(self):
        self.page_header("Stok Masuk / Keluar", "Catat penambahan dan pengeluaran stok serta lihat riwayat pergerakan.")
        body=self.content()
        panel=tk.Frame(body,bg=WHITE,padx=20,pady=18,highlightbackground=BORDER,highlightthickness=1)
        panel.pack(fill="x",pady=(0,15))
        with db_connect() as con:meds=con.execute("SELECT id,name,stock FROM medicines ORDER BY name").fetchall()
        options=[f"{m['id']} | {m['name']} (stok {m['stock']})" for m in meds]
        tk.Label(panel,text="Obat",bg=WHITE,fg=TEXT,font=("Segoe UI",9,"bold")).grid(row=0,column=0,sticky="w",padx=5)
        medvar=tk.StringVar()
        ttk.Combobox(panel,textvariable=medvar,values=options,state="readonly",width=38).grid(row=1,column=0,padx=5,pady=6,ipady=4)
        tk.Label(panel,text="Jenis Pergerakan",bg=WHITE,fg=TEXT,font=("Segoe UI",9,"bold")).grid(row=0,column=1,sticky="w",padx=5)
        movement=tk.StringVar(value="Masuk")
        ttk.Combobox(panel,textvariable=movement,values=["Masuk","Keluar"],state="readonly",width=16).grid(row=1,column=1,padx=5,pady=6,ipady=4)
        tk.Label(panel,text="Jumlah",bg=WHITE,fg=TEXT,font=("Segoe UI",9,"bold")).grid(row=0,column=2,sticky="w",padx=5)
        qty=ttk.Entry(panel,width=10);qty.grid(row=1,column=2,padx=5,pady=6,ipady=4)
        tk.Label(panel,text="Keterangan",bg=WHITE,fg=TEXT,font=("Segoe UI",9,"bold")).grid(row=0,column=3,sticky="w",padx=5)
        note=ttk.Entry(panel,width=28);note.grid(row=1,column=3,padx=5,pady=6,ipady=4)
        def save():
            if not medvar.get():messagebox.showwarning("Pilih obat","Pilih obat.");return
            try:q=int(qty.get())
            except:messagebox.showerror("Jumlah","Jumlah harus angka bulat.");return
            if q<=0:messagebox.showerror("Jumlah","Jumlah harus lebih dari nol.");return
            mid=int(medvar.get().split("|")[0]);mv=movement.get()
            with db_connect() as con:
                m=con.execute("SELECT stock FROM medicines WHERE id=?",(mid,)).fetchone()
                if mv=="Keluar" and q>m["stock"]:
                    messagebox.showerror("Stok tidak cukup","Jumlah keluar melebihi stok tersedia.");return
                con.execute("UPDATE medicines SET stock=stock+? WHERE id=?",((q if mv=="Masuk" else -q),mid))
                con.execute("""INSERT INTO stock_logs(medicine_id,movement,qty,note,created_at,user_name)
                    VALUES(?,?,?,?,?,?)""",(mid,mv,q,note.get().strip(),datetime.now().strftime("%Y-%m-%d %H:%M:%S"),self.user["full_name"]))
            messagebox.showinfo("Berhasil",f"Stok {mv.lower()} berhasil dicatat.");self.show_page("Stok Masuk / Keluar")
        self.action_button(panel,"SIMPAN PERGERAKAN STOK",save).grid(row=1,column=4,padx=12)
        tk.Label(body,text="Riwayat Stok",bg=BG,fg=NAVY,font=("Segoe UI",12,"bold")).pack(anchor="w",pady=(0,8))
        tree=self.make_tree(body,("date","medicine","movement","qty","note","user"),
            ("Tanggal","Nama Obat","Jenis","Jumlah","Keterangan","Petugas"),(145,190,90,70,260,130),12)
        with db_connect() as con:rows=con.execute("""SELECT s.*,m.name FROM stock_logs s JOIN medicines m ON m.id=s.medicine_id ORDER BY s.id DESC LIMIT 200""").fetchall()
        for r in rows:tree.insert("","end",values=(r["created_at"],r["name"],r["movement"],r["qty"],r["note"],r["user_name"]))

    def page_reports(self):
        self.page_header("Laporan Penjualan", "Filter transaksi berdasarkan tanggal dan ekspor laporan.")
        body=self.content()
        bar=tk.Frame(body,bg=WHITE,padx=15,pady=13,highlightbackground=BORDER,highlightthickness=1)
        bar.pack(fill="x",pady=(0,13))
        tk.Label(bar,text="Dari tanggal",bg=WHITE,fg=TEXT).pack(side="left")
        self.report_from=ttk.Entry(bar,width=14);self.report_from.insert(0,date.today().replace(day=1).strftime("%Y-%m-%d"));self.report_from.pack(side="left",padx=8,ipady=3)
        tk.Label(bar,text="Sampai",bg=WHITE,fg=TEXT).pack(side="left")
        self.report_to=ttk.Entry(bar,width=14);self.report_to.insert(0,today());self.report_to.pack(side="left",padx=8,ipady=3)
        self.action_button(bar,"Tampilkan",self.refresh_reports).pack(side="left",padx=5)
        self.action_button(bar,"Export Excel",self.export_excel,"#239B70").pack(side="right",padx=5)
        self.action_button(bar,"Export PDF",self.export_pdf,"#C76C55").pack(side="right")
        summary=tk.Frame(body,bg=BG);summary.pack(fill="x",pady=(0,12))
        self.report_count=self.card(summary,"Jumlah Transaksi","0","Pada periode terpilih")
        self.report_revenue=self.card(summary,"Total Penjualan",rupiah(0),"Termasuk pajak",GREEN)
        self.report_count.pack(side="left",fill="x",expand=True,padx=(0,8))
        self.report_revenue.pack(side="left",fill="x",expand=True,padx=(8,0))
        self.report_tree=self.make_tree(body,("invoice","date","customer","subtotal","tax","total","cashier"),
            ("Invoice","Tanggal","Pelanggan","Subtotal","Pajak","Total","Kasir"),
            (150,145,150,115,100,115,130),15)
        self.refresh_reports()

    def report_rows(self):
        start=self.report_from.get().strip();end=self.report_to.get().strip()
        datetime.strptime(start,"%Y-%m-%d");datetime.strptime(end,"%Y-%m-%d")
        if start>end:raise ValueError("Tanggal awal tidak boleh melewati tanggal akhir.")
        with db_connect() as con:
            rows=con.execute("""SELECT * FROM sales WHERE date(created_at)>=date(?) AND date(created_at)<=date(?) ORDER BY id DESC""",(start,end)).fetchall()
        return rows

    def refresh_reports(self):
        try:
            rows=self.report_rows()
            for x in self.report_tree.get_children():self.report_tree.delete(x)
            for r in rows:self.report_tree.insert("","end",values=(r["invoice"],r["created_at"],r["customer_name"],rupiah(r["subtotal"]),rupiah(r["tax"]),rupiah(r["total"]),r["cashier"]))
            total=sum(r["total"] for r in rows)
            self.report_count.winfo_children()[1].winfo_children()[1].configure(text=str(len(rows)))
            self.report_revenue.winfo_children()[1].winfo_children()[1].configure(text=rupiah(total))
        except Exception as e:messagebox.showerror("Filter laporan",str(e))

    def export_excel(self):
        try:rows=self.report_rows()
        except Exception as e:messagebox.showerror("Filter laporan",str(e));return
        filename=filedialog.asksaveasfilename(defaultextension=".xlsx",filetypes=[("Excel","*.xlsx")],initialfile="Laporan_Penjualan.xlsx")
        if not filename:return
        try:
            from openpyxl import Workbook
            from openpyxl.styles import Font,PatternFill,Alignment
            wb=Workbook();ws=wb.active;ws.title="Laporan Penjualan"
            ws.append(["SEHATIA APOTEK - LAPORAN PENJUALAN"])
            ws.append([f"Periode: {self.report_from.get()} s.d. {self.report_to.get()}"])
            ws.append(["Invoice","Tanggal","Pelanggan","Subtotal","Pajak","Total","Kasir"])
            for r in rows:ws.append([r["invoice"],r["created_at"],r["customer_name"],r["subtotal"],r["tax"],r["total"],r["cashier"]])
            for cell in ws[3]:
                cell.font=Font(bold=True,color="FFFFFF");cell.fill=PatternFill("solid",fgColor="172B4D")
            for col,width in zip("ABCDEFG",[24,22,22,16,14,16,20]):ws.column_dimensions[col].width=width
            ws.freeze_panes="A4";wb.save(filename)
            messagebox.showinfo("Berhasil","Laporan Excel berhasil dibuat.")
        except ImportError:messagebox.showerror("Library belum tersedia","Install library dengan perintah: pip install openpyxl")
        except Exception as e:messagebox.showerror("Export gagal",str(e))

    def export_pdf(self):
        try:rows=self.report_rows()
        except Exception as e:messagebox.showerror("Filter laporan",str(e));return
        filename=filedialog.asksaveasfilename(defaultextension=".pdf",filetypes=[("PDF","*.pdf")],initialfile="Laporan_Penjualan.pdf")
        if not filename:return
        try:
            from reportlab.lib import colors
            from reportlab.lib.pagesizes import A4,landscape
            from reportlab.platypus import SimpleDocTemplate,Table,TableStyle,Paragraph,Spacer
            from reportlab.lib.styles import getSampleStyleSheet,ParagraphStyle
            from reportlab.lib.enums import TA_CENTER
            doc=SimpleDocTemplate(filename,pagesize=landscape(A4),rightMargin=28,leftMargin=28,topMargin=28,bottomMargin=28)
            styles=getSampleStyleSheet()
            title=ParagraphStyle("Title2",parent=styles["Title"],textColor=colors.HexColor("#172B4D"),alignment=TA_CENTER)
            story=[Paragraph("SEHATIA APOTEK",title),Paragraph("LAPORAN PENJUALAN",styles["Heading2"]),
                   Paragraph(f"Periode: {self.report_from.get()} s.d. {self.report_to.get()}",styles["Normal"]),Spacer(1,14)]
            data=[["Invoice","Tanggal","Pelanggan","Subtotal","Pajak","Total","Kasir"]]
            for r in rows:data.append([r["invoice"],r["created_at"],r["customer_name"],rupiah(r["subtotal"]),rupiah(r["tax"]),rupiah(r["total"]),r["cashier"]])
            table=Table(data,repeatRows=1,colWidths=[100,105,105,85,75,85,90])
            table.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,0),colors.HexColor("#172B4D")),
                ("TEXTCOLOR",(0,0),(-1,0),colors.white),("FONTNAME",(0,0),(-1,0),"Helvetica-Bold"),
                ("GRID",(0,0),(-1,-1),.4,colors.HexColor("#D9E2EC")),("FONTSIZE",(0,0),(-1,-1),8),
                ("ROWBACKGROUNDS",(0,1),(-1,-1),[colors.white,colors.HexColor("#F1F5F9")]),
                ("PADDING",(0,0),(-1,-1),7)]))
            story.append(table);doc.build(story)
            messagebox.showinfo("Berhasil","Laporan PDF berhasil dibuat.")
        except ImportError:messagebox.showerror("Library belum tersedia","Install library dengan perintah: pip install reportlab")
        except Exception as e:messagebox.showerror("Export gagal",str(e))


def main():
    init_db()
    root=tk.Tk()
    SehatiaApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
