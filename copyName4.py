import os
import re
import tkinter as tk
from tkinter import ttk, filedialog
from pathlib import Path

def natural_key(text):
    """
    Converte 'Pasta10' em ['pasta', 10]
    """
    return [
        int(t) if t.isdigit() else t.lower()
        for t in re.split(r'(\d+)', text)
    ]

class FileScannerApp(tk.Tk):
    def __init__(self):
        super().__init__()

        self.title("Scanner de Arquivos – Ordenação Numérica")
        self.geometry("1200x600")

        self.files = []
        self.base_path = None

        self._build_ui()
        self._bind_scroll()

    def _build_ui(self):
        top = ttk.Frame(self)
        top.pack(fill="x", padx=10, pady=5)

        ttk.Button(top, text="Escolher pasta", command=self.choose_folder).pack(side="left")

        ttk.Label(top, text="Ordenar por:").pack(side="left", padx=(10, 3))
        self.sort_var = tk.StringVar(value="Pasta")
        self.sort_combo = ttk.Combobox(
            top,
            values=["Nome", "Tamanho", "Data", "Pasta"],
            state="readonly",
            width=12
        )
        self.sort_combo.pack(side="left")
        self.sort_combo.current(3)
        self.sort_combo.bind("<<ComboboxSelected>>", lambda e: self.refresh_list())

        ttk.Label(top, text="Ordem:").pack(side="left", padx=(10, 3))
        self.order_var = tk.StringVar(value="Crescente")
        self.order_combo = ttk.Combobox(
            top,
            values=["Crescente", "Decrescente"],
            state="readonly",
            width=12
        )
        self.order_combo.pack(side="left")
        self.order_combo.current(0)
        self.order_combo.bind("<<ComboboxSelected>>", lambda e: self.refresh_list())

        ttk.Label(top, text="Tipo:").pack(side="left", padx=(10, 3))
        self.ext_var = tk.StringVar(value="Todos")
        self.ext_combo = ttk.Combobox(top, state="readonly", width=10)
        self.ext_combo.pack(side="left")
        self.ext_combo.bind("<<ComboboxSelected>>", lambda e: self.refresh_list())

        ttk.Label(top, text="Filtro nome:").pack(side="left", padx=(10, 3))
        self.filter_var = tk.StringVar()
        self.filter_var.trace_add("write", lambda *_: self.refresh_list())
        ttk.Entry(top, textvariable=self.filter_var, width=25).pack(side="left")

        container = ttk.Frame(self)
        container.pack(fill="both", expand=True, padx=10, pady=5)

        self.canvas = tk.Canvas(container)
        self.scrollbar = ttk.Scrollbar(container, orient="vertical", command=self.canvas.yview)
        self.list_frame = ttk.Frame(self.canvas)

        self.list_frame.bind(
            "<Configure>",
            lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all"))
        )

        self.canvas.create_window((0, 0), window=self.list_frame, anchor="nw")
        self.canvas.configure(yscrollcommand=self.scrollbar.set)

        self.canvas.pack(side="left", fill="both", expand=True)
        self.scrollbar.pack(side="right", fill="y")

    def _bind_scroll(self):
        self.bind_all("<MouseWheel>", self._on_mousewheel)
        self.bind_all("<Button-4>", self._on_mousewheel)
        self.bind_all("<Button-5>", self._on_mousewheel)
        self.bind_all("<Prior>", lambda e: self.canvas.yview_scroll(-1, "page"))
        self.bind_all("<Next>", lambda e: self.canvas.yview_scroll(1, "page"))

    def _on_mousewheel(self, event):
        if event.num == 5 or event.delta < 0:
            self.canvas.yview_scroll(1, "units")
        elif event.num == 4 or event.delta > 0:
            self.canvas.yview_scroll(-1, "units")

    def choose_folder(self):
        path = filedialog.askdirectory()
        if not path:
            return

        self.base_path = Path(path)
        self.scan_files()
        self.refresh_list()

    def scan_files(self):
        self.files.clear()
        extensions = set()

        for root, _, filenames in os.walk(self.base_path):
            for name in filenames:
                full = Path(root) / name
                try:
                    stat = full.stat()
                except OSError:
                    continue

                ext = full.suffix.lower() or "(sem)"

                self.files.append({
                    "name": name,
                    "path": str(full),
                    "folder": str(full.parent),
                    "folder_name": full.parent.name,
                    "ext": ext,
                    "size": stat.st_size,
                    "mtime": stat.st_mtime
                })

                extensions.add(ext)

        self.ext_combo["values"] = ["Todos"] + sorted(extensions)
        self.ext_var.set("Todos")

    def refresh_list(self):
        for w in self.list_frame.winfo_children():
            w.destroy()

        if not self.files:
            return

        files = self.files[:]

        filtro = self.filter_var.get().lower()
        if filtro:
            files = [f for f in files if filtro in f["name"].lower()]

        if self.ext_var.get() != "Todos":
            files = [f for f in files if f["ext"] == self.ext_var.get()]

        reverse = self.order_var.get() == "Decrescente"
        mode = self.sort_var.get()

        if mode == "Pasta":
            folders = {}
            for f in files:
                folders.setdefault(f["folder"], []).append(f)

            # ordena arquivos dentro da pasta (numérico)
            for folder in folders:
                folders[folder].sort(
                    key=lambda x: natural_key(x["name"]),
                    reverse=reverse
                )

            # ordena pastas numericamente
            ordered_folders = sorted(
                folders.keys(),
                key=lambda p: natural_key(Path(p).name),
                reverse=reverse
            )

            for folder in ordered_folders:
                ttk.Label(
                    self.list_frame,
                    text=f"📁 {folder}",
                    font=("TkDefaultFont", 10, "bold")
                ).pack(fill="x", pady=(8, 2))

                for f in folders[folder]:
                    self._add_row(f)
            return

        # outros modos
        if mode == "Nome":
            files.sort(key=lambda x: natural_key(x["name"]), reverse=reverse)
        elif mode == "Tamanho":
            files.sort(key=lambda x: x["size"], reverse=reverse)
        elif mode == "Data":
            files.sort(key=lambda x: x["mtime"], reverse=reverse)

        for f in files:
            self._add_row(f)

    def _add_row(self, f):
        row = ttk.Frame(self.list_frame)
        row.pack(fill="x", pady=1)

        ttk.Label(row, text=f["name"], width=35, anchor="w").pack(side="left", padx=(0, 5))

        ttk.Button(
            row,
            text="Copiar",
            width=8,
            command=lambda p=f["path"]: self.copy_path(p)
        ).pack(side="left", padx=(0, 10))

        ttk.Label(row, text=f["path"], anchor="w").pack(side="left", fill="x", expand=True)

    def copy_path(self, text):
        self.clipboard_clear()
        self.clipboard_append(text)
        self.update()

if __name__ == "__main__":
    FileScannerApp().mainloop()
