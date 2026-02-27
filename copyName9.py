import os
import re
import json
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from pathlib import Path
from datetime import datetime
import subprocess
import sys

FAVORITES_FILE = "favorites.json"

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

        self.title("Gerenciador de Arquivos Avançado")
        self.geometry("1500x750")

        self.files = []
        self.current_path = Path.home()

        self._build_ui()
        self.load_favorites()
        self.load_directory(self.current_path)

    # ================= UI =================

    def _build_ui(self):
        main_frame = ttk.Frame(self)
        main_frame.pack(fill="both", expand=True)

        sidebar = ttk.Frame(main_frame, width=300)
        sidebar.pack(side="left", fill="y")

        ttk.Label(sidebar, text="Favoritos", font=("TkDefaultFont", 10, "bold")).pack(pady=5)

        self.fav_tree = ttk.Treeview(sidebar, show="tree")
        self.fav_tree.pack(fill="both", expand=True, padx=5)
        self.fav_tree.bind("<Double-1>", self.open_favorite)

        ttk.Button(sidebar, text="Adicionar aos Favoritos", command=self.add_favorite).pack(pady=5)
        ttk.Button(sidebar, text="Remover Selecionado", command=self.remove_favorite).pack(pady=2)

        right_frame = ttk.Frame(main_frame)
        right_frame.pack(side="left", fill="both", expand=True)

        top = ttk.Frame(right_frame)
        top.pack(fill="x", pady=5)

        ttk.Label(top, text="Caminho:").pack(side="left", padx=5)

        self.path_var = tk.StringVar()
        self.path_entry = ttk.Entry(top, textvariable=self.path_var, width=80)
        self.path_entry.pack(side="left", padx=5)
        self.path_entry.bind("<Return>", self.enter_path)

        ttk.Button(top, text="Ir", command=self.enter_path).pack(side="left")
        ttk.Button(top, text="Escolher", command=self.choose_folder).pack(side="left", padx=5)

        ttk.Label(top, text="Categoria:").pack(side="left", padx=(20, 5))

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

        columns = ("Extensão", "Tamanho (MB)", "Modificado")
        self.tree = ttk.Treeview(right_frame, columns=columns, show="tree headings")

        self.tree.heading("#0", text="Nome")
        self.tree.column("#0", width=400)

        for col in columns:
            self.tree.heading(col, text=col)
            self.tree.column(col, width=150)

        self.tree.pack(fill="both", expand=True)

        scrollbar = ttk.Scrollbar(right_frame, orient="vertical", command=self.tree.yview)
        scrollbar.pack(side="right", fill="y")
        self.tree.configure(yscrollcommand=scrollbar.set)

        self.tree.bind("<Double-1>", self.open_item)

        # 🔥 NOVO: copiar nome a cada clique esquerdo
        self.tree.bind("<ButtonRelease-1>", self.copy_name_on_click)

        self.menu = tk.Menu(self, tearoff=0)
        self.menu.add_command(label="📂 Abrir Arquivo", command=self.open_selected)
        self.menu.add_command(label="📁 Abrir Pasta", command=self.open_folder_selected)
        self.menu.add_separator()
        self.menu.add_command(label="📋 Copiar Caminho Completo", command=self.copy_selected)

        self.tree.bind("<Button-3>", self.show_context_menu)

        btn_frame = ttk.Frame(right_frame)
        btn_frame.pack(fill="x", pady=5)

        ttk.Button(
            btn_frame,
            text="📋 Copiar Caminho Completo do Selecionado",
            command=self.copy_selected
        ).pack(side="left", padx=10)

    # ================= FUNÇÃO NOVA =================

    def copy_name_on_click(self, event=None):
        item_id = self.tree.identify_row(event.y)
        if not item_id:
            return

        item = self.tree.item(item_id)

        if item["text"].startswith("📁"):
            return

        file_name = item["text"]

        self.clipboard_clear()
        self.clipboard_append(file_name)
        self.update()

    # ================= RESTANTE DO CÓDIGO =================

    def load_directory(self, path):
        path = Path(path)
        if not path.exists():
            messagebox.showerror("Erro", "Caminho inválido.")
            return

        self.current_path = path
        self.path_var.set(str(path))
        self.scan_files()
        self.refresh_list()

    def choose_folder(self):
        path = filedialog.askdirectory()
        if path:
            self.load_directory(path)

    def enter_path(self, event=None):
        self.load_directory(self.path_var.get())

    def scan_files(self):
        self.files.clear()
        try:
            for root, _, filenames in os.walk(self.current_path):
                for name in filenames:
                    full = Path(root) / name
                    try:
                        stat = full.stat()
                    except:
                        continue

                    self.files.append({
                        "name": name,
                        "ext": full.suffix.lower(),
                        "size": round(stat.st_size / (1024 * 1024), 2),
                        "mtime": datetime.fromtimestamp(stat.st_mtime).strftime("%d/%m/%Y %H:%M"),
                        "folder": str(full.parent),
                        "full_path": str(full)
                    })
        except PermissionError:
            messagebox.showwarning("Aviso", "Sem permissão para acessar esta pasta.")

    def refresh_list(self):
        for i in self.tree.get_children():
            self.tree.delete(i)

        files = self.files[:]

        category = self.category_var.get()
        extensions = FILE_CATEGORIES.get(category)

        if extensions:
            files = [f for f in files if f["ext"] in extensions]

        files.sort(key=lambda x: natural_key(x["full_path"]))

        node_map = {}
        root_id = self.tree.insert("", "end", text=f"📁 {self.current_path.name}", open=True)
        node_map[str(self.current_path)] = root_id

        for f in files:
            folder_path = Path(f["folder"])
            relative_parts = folder_path.relative_to(self.current_path).parts

            current_parent = root_id
            progressive_path = str(self.current_path)

            for part in relative_parts:
                progressive_path = os.path.join(progressive_path, part)

                if progressive_path not in node_map:
                    node_id = self.tree.insert(
                        current_parent,
                        "end",
                        text=f"📁 {part}",
                        open=False
                    )
                    node_map[progressive_path] = node_id

                current_parent = node_map[progressive_path]

            self.tree.insert(
                current_parent,
                "end",
                text=f["name"],
                values=(f["ext"], f["size"], f["mtime"])
            )

    def get_selected_path(self):
        selected = self.tree.selection()
        if not selected:
            messagebox.showinfo("Aviso", "Selecione um arquivo.")
            return None

        item_id = selected[0]
        parent = self.tree.parent(item_id)

        if not parent:
            return None

        parts = []
        current = item_id

        while current:
            item = self.tree.item(current)
            name = item["text"].replace("📁 ", "")
            parts.insert(0, name)
            current = self.tree.parent(current)

        full_path = Path(self.current_path, *parts[1:])
        return str(full_path)

    def copy_selected(self):
        path = self.get_selected_path()
        if not path:
            return

        self.clipboard_clear()
        self.clipboard_append(path)
        self.update()
        messagebox.showinfo("Copiado", "Caminho completo copiado.")

    def open_selected(self):
        path = self.get_selected_path()
        if path:
            self.open_path(path)

    def open_folder_selected(self):
        path = self.get_selected_path()
        if path:
            self.open_path(str(Path(path).parent))

    def open_item(self, event):
        self.open_selected()

    def open_path(self, path):
        if sys.platform.startswith("linux"):
            subprocess.Popen(["xdg-open", path])
        elif sys.platform.startswith("win"):
            os.startfile(path)
        elif sys.platform.startswith("darwin"):
            subprocess.Popen(["open", path])

    def show_context_menu(self, event):
        item = self.tree.identify_row(event.y)
        if item:
            self.tree.selection_set(item)
            self.menu.post(event.x_root, event.y_root)

    def load_favorites(self):
        self.favorites = []
        if os.path.exists(FAVORITES_FILE):
            with open(FAVORITES_FILE, "r") as f:
                self.favorites = json.load(f)
        self.refresh_favorites()

    def save_favorites(self):
        with open(FAVORITES_FILE, "w") as f:
            json.dump(self.favorites, f, indent=4)

    def refresh_favorites(self):
        for i in self.fav_tree.get_children():
            self.fav_tree.delete(i)
        for fav in self.favorites:
            self.fav_tree.insert("", "end", text=fav)

    def add_favorite(self):
        path = str(self.current_path)
        if path not in self.favorites:
            self.favorites.append(path)
            self.save_favorites()
            self.refresh_favorites()

    def remove_favorite(self):
        selected = self.fav_tree.selection()
        if not selected:
            return
        item = self.fav_tree.item(selected[0])
        path = item["text"]
        self.favorites.remove(path)
        self.save_favorites()
        self.refresh_favorites()

    def open_favorite(self, event):
        selected = self.fav_tree.selection()
        if not selected:
            return
        path = self.fav_tree.item(selected[0])["text"]
        self.load_directory(path)


if __name__ == "__main__":
    FileScannerApp().mainloop()
