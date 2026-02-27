import os
import tkinter as tk
from tkinter import ttk, filedialog
from pathlib import Path

class FileScannerApp(tk.Tk):
    def __init__(self):
        super().__init__()

        self.title("Scanner de Arquivos – Copiar Caminho")
        self.geometry("1100x600")

        self.files = []
        self.base_path = None

        self._build_ui()
        self._bind_scroll()

    def _build_ui(self):
        top = ttk.Frame(self)
        top.pack(fill="x", padx=10, pady=5)

        ttk.Button(top, text="Escolher pasta", command=self.choose_folder).pack(side="left")

        ttk.Label(top, text="Ordenar:").pack(side="left", padx=(10, 3))

        self.sort_var = tk.StringVar(value="Nome (A-Z)")
        self.sort_combo = ttk.Combobox(
            top,
            values=["Nome (A-Z)", "Nome (Z-A)", "Tamanho", "Data"],
            textvariable=self.sort_var,
            state="readonly",
            width=15
        )
        self.sort_combo.pack(side="left")
        self.sort_combo.bind("<<ComboboxSelected>>", lambda e: self.refresh_list())

        ttk.Label(top, text="Filtro:").pack(side="left", padx=(10, 3))
        self.filter_var = tk.StringVar()
        self.filter_var.trace_add("write", lambda *_: self.refresh_list())
        ttk.Entry(top, textvariable=self.filter_var, width=30).pack(side="left")

        # Container principal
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
        self.bind_all("<Button-4>", self._on_mousewheel)  # Linux
        self.bind_all("<Button-5>", self._on_mousewheel)
        self.bind_all("<Prior>", lambda e: self.canvas.yview_scroll(-1, "page"))  # PageUp
        self.bind_all("<Next>", lambda e: self.canvas.yview_scroll(1, "page"))    # PageDown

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

        for root, _, filenames in os.walk(self.base_path):
            for name in filenames:
                full = Path(root) / name
                try:
                    stat = full.stat()
                except OSError:
                    continue

                self.files.append({
                    "name": name,
                    "path": str(full),
                    "size": stat.st_size,
                    "mtime": stat.st_mtime
                })

    def refresh_list(self):
        for w in self.list_frame.winfo_children():
            w.destroy()

        if not self.files:
            return

        files = self.files[:]

        mode = self.sort_var.get()
        if mode == "Nome (A-Z)":
            files.sort(key=lambda x: x["name"].lower())
        elif mode == "Nome (Z-A)":
            files.sort(key=lambda x: x["name"].lower(), reverse=True)
        elif mode == "Tamanho":
            files.sort(key=lambda x: x["size"], reverse=True)
        elif mode == "Data":
            files.sort(key=lambda x: x["mtime"], reverse=True)

        filtro = self.filter_var.get().lower()
        if filtro:
            files = [f for f in files if filtro in f["name"].lower()]

        for f in files:
            row = ttk.Frame(self.list_frame)
            row.pack(fill="x", pady=1)

            # Nome (coluna fixa)
            ttk.Label(
                row,
                text=f["name"],
                width=35,
                anchor="w"
            ).pack(side="left", padx=(0, 5))

            # Botão SEMPRE visível
            ttk.Button(
                row,
                text="Copiar",
                width=8,
                command=lambda p=f["path"]: self.copy_path(p)
            ).pack(side="left", padx=(0, 10))

            # Caminho (expande)
            ttk.Label(
                row,
                text=f["path"],
                anchor="w"
            ).pack(side="left", fill="x", expand=True)

    def copy_path(self, text):
        self.clipboard_clear()
        self.clipboard_append(text)
        self.update()

if __name__ == "__main__":
    FileScannerApp().mainloop()
