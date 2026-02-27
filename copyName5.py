import os
import re
import tkinter as tk
from tkinter import ttk, filedialog
from pathlib import Path
from datetime import datetime

def natural_key(text):
    return [
        int(t) if t.isdigit() else t.lower()
        for t in re.split(r'(\d+)', text)
    ]

FILE_CATEGORIES = {
    "Todos": None,
    "Vídeos": {".mp4", ".mkv", ".avi", ".mov", ".wmv", ".flv", ".webm", ".m4v"},
    "Texto": {".txt", ".md", ".log", ".csv", ".json", ".xml"},
    "Web": {".html", ".htm", ".css", ".js", ".php"},
    "Imagens": {".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp"},
    "PDF": {".pdf"},
    "Compactados": {".zip", ".rar", ".7z", ".tar", ".gz"}
}

class FileScannerApp(tk.Tk):
    def __init__(self):
        super().__init__()

        self.title("Scanner de Arquivos – Versão Otimizada")
        self.geometry("1200x600")

        self.files = []
        self.base_path = None

        self._build_ui()

    def _build_ui(self):
        top = ttk.Frame(self)
        top.pack(fill="x", padx=10, pady=5)

        ttk.Button(top, text="Escolher pasta", command=self.choose_folder).pack(side="left")

        ttk.Label(top, text="Categoria:").pack(side="left", padx=(15, 5))

        self.category_var = tk.StringVar(value="Todos")
        self.category_combo = ttk.Combobox(
            top,
            values=list(FILE_CATEGORIES.keys()),
            textvariable=self.category_var,
            state="readonly",
            width=15
        )
        self.category_combo.pack(side="left")
        self.category_combo.bind("<<ComboboxSelected>>", lambda e: self.refresh_list())

        ttk.Label(top, text="Filtro nome:").pack(side="left", padx=(15, 5))
        self.filter_var = tk.StringVar()
        self.filter_var.trace_add("write", lambda *_: self.refresh_list())
        ttk.Entry(top, textvariable=self.filter_var, width=25).pack(side="left")

        # Treeview
        columns = ("Nome", "Extensão", "Tamanho (MB)", "Modificado", "Caminho")
        self.tree = ttk.Treeview(self, columns=columns, show="headings")

        for col in columns:
            self.tree.heading(col, text=col)
            self.tree.column(col, anchor="w")

        self.tree.column("Nome", width=200)
        self.tree.column("Extensão", width=80)
        self.tree.column("Tamanho (MB)", width=120)
        self.tree.column("Modificado", width=150)
        self.tree.column("Caminho", width=500)

        self.tree.pack(fill="both", expand=True, padx=10, pady=5)

        scrollbar = ttk.Scrollbar(self, orient="vertical", command=self.tree.yview)
        scrollbar.pack(side="right", fill="y")
        self.tree.configure(yscrollcommand=scrollbar.set)

        self.tree.bind("<Double-1>", self.copy_selected)

    def choose_folder(self):
        path = filedialog.askdirectory()
        if not path:
            return

        self.base_path = Path(path)
        self.scan_files()
        self.refresh_list()

    def scan_files(self):
        self.files.clear()

        for root, _, filenames in os.walk(self.base_path):
            for name in filenames:
                full = Path(root) / name
                try:
                    stat = full.stat()
                except OSError:
                    continue

                ext = full.suffix.lower()

                self.files.append({
                    "name": name,
                    "path": str(full),
                    "ext": ext,
                    "size": round(stat.st_size / (1024 * 1024), 2),
                    "mtime": datetime.fromtimestamp(stat.st_mtime).strftime("%d/%m/%Y %H:%M")
                })

    def refresh_list(self):
        for item in self.tree.get_children():
            self.tree.delete(item)

        if not self.files:
            return

        files = self.files[:]

        # Filtro por nome
        filtro = self.filter_var.get().lower()
        if filtro:
            files = [f for f in files if filtro in f["name"].lower()]

        # Filtro por categoria
        category = self.category_var.get()
        extensions = FILE_CATEGORIES.get(category)

        if extensions:
            files = [f for f in files if f["ext"] in extensions]

        # Ordenação natural por nome
        files.sort(key=lambda x: natural_key(x["name"]))

        for f in files:
            self.tree.insert("", "end", values=(
                f["name"],
                f["ext"],
                f["size"],
                f["mtime"],
                f["path"]
            ))

    def copy_selected(self, event):
        selected = self.tree.selection()
        if not selected:
            return

        item = self.tree.item(selected[0])
        path = item["values"][4]

        self.clipboard_clear()
        self.clipboard_append(path)
        self.update()

if __name__ == "__main__":
    FileScannerApp().mainloop()
