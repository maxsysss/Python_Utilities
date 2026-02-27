import os
import subprocess
import threading
import sys
import json
from pathlib import Path
from tkinter import *
from tkinter import ttk, filedialog, messagebox

VIDEO_EXTS = {'.mp4','.mkv','.avi','.mov','.flv','.wmv','.webm','.mpeg','.mpg','.m4v'}
STATE_FILE = ".converted_state.json"

# ================= UTIL =================
def sizeof_fmt(num):
    if num is None:
        return "-"
    for unit in ["B","KB","MB","GB","TB"]:
        if num < 1024:
            return f"{num:.1f}{unit}"
        num /= 1024
    return f"{num:.1f}PB"

def open_folder(path):
    if path.exists():
        subprocess.Popen(["xdg-open", str(path)])

# ================= APP =================
class HandBrakeLikeApp(Tk):
    def __init__(self):
        super().__init__()

        script_name = Path(sys.argv[0]).name
        self.title(f"{script_name} – Conversor de Vídeo – Estilo HandBrake (AMD VAAPI)")
        self.geometry("1350x900")

        self.source_dir = StringVar()
        self.video_codec = StringVar(value="hevc_vaapi")
        self.qp = IntVar(value=26)
        self.audio_codec = StringVar(value="copy")
        self.hwaccel = StringVar(value="vaapi")
        self.device = StringVar(value="/dev/dri/renderD128")
        self.vf_extra = StringVar(value="format=nv12,hwupload")

        self.delete_name = StringVar()
        self.delete_not_name = StringVar()
        self.delete_ext = StringVar()
        self.rename_remove = StringVar()
        self.rename_folders = BooleanVar(value=False)

        self.stop_flag = threading.Event()
        self.current_process = None

        self.video_items = []
        self.total_saved = 0
        self.converted_set = self._load_state()

        self._build_ui()

    # ================= STATE =================
    def _load_state(self):
        if Path(STATE_FILE).exists():
            try:
                return set(json.loads(Path(STATE_FILE).read_text()))
            except Exception:
                return set()
        return set()

    def _save_state(self):
        Path(STATE_FILE).write_text(json.dumps(sorted(self.converted_set)))

    # ================= UI =================
    def _build_ui(self):
        top = Frame(self); top.pack(fill=X, padx=10, pady=5)
        Entry(top, textvariable=self.source_dir, width=80).pack(side=LEFT)
        Button(top, text="Browse", command=self.pick_source).pack(side=LEFT, padx=5)
        Button(top, text="Open Source Folder",
               command=lambda: open_folder(Path(self.source_dir.get()))).pack(side=LEFT, padx=10)

        self.count_lbl = Label(top, text="0 arquivos")
        self.count_lbl.pack(side=LEFT, padx=20)

        nb = ttk.Notebook(self)
        nb.pack(fill=BOTH, expand=True, padx=10, pady=5)

        self._tab_video(nb)
        self._tab_audio(nb)
        self._tab_tools(nb)
        self._tab_files(nb)

        # ===== Lista principal com scroll =====
        box = Frame(self); box.pack(fill=BOTH, expand=True, padx=10)
        self.canvas = Canvas(box)
        scroll = ttk.Scrollbar(box, orient=VERTICAL, command=self.canvas.yview)
        self.list_frame = Frame(self.canvas)

        self.list_frame.bind(
            "<Configure>",
            lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all"))
        )

        self.canvas.create_window((0,0), window=self.list_frame, anchor="nw")
        self.canvas.configure(yscrollcommand=scroll.set)

        self.canvas.pack(side=LEFT, fill=BOTH, expand=True)
        scroll.pack(side=RIGHT, fill=Y)

        # Função para rolagem com mouse
        def _on_mousewheel_main(event):
            if event.num == 4 or (hasattr(event, 'delta') and event.delta > 0):
                self.canvas.yview_scroll(-1, "units")
            elif event.num == 5 or (hasattr(event, 'delta') and event.delta < 0):
                self.canvas.yview_scroll(1, "units")

        # Vincula eventos de rolagem a toda a aplicação
        self.bind_all("<MouseWheel>", _on_mousewheel_main)
        self.bind_all("<Button-4>", _on_mousewheel_main)
        self.bind_all("<Button-5>", _on_mousewheel_main)

        btns = Frame(self); btns.pack(fill=X, padx=10, pady=5)

        Button(btns, text="Marcar todos", command=lambda:self.toggle_all(True)).pack(side=LEFT)
        Button(btns, text="Desmarcar todos", command=lambda:self.toggle_all(False)).pack(side=LEFT, padx=5)
        Button(btns, text="✓ Todos Excluir", command=lambda:self.toggle_delete_all(True)).pack(side=LEFT, padx=15)
        Button(btns, text="✗ Nenhum Excluir", command=lambda:self.toggle_delete_all(False)).pack(side=LEFT, padx=5)
        Button(btns, text="Limpar lista", command=self.clear_list).pack(side=LEFT, padx=15)

        Button(btns, text="Start", bg="#4CAF50", fg="white", command=self.start).pack(side=RIGHT)
        Button(btns, text="Stop", bg="#E53935", fg="white", command=self.stop).pack(side=RIGHT, padx=5)

        self.saved_lbl = Label(btns, text="Espaço economizado: 0 B")
        self.saved_lbl.pack(side=RIGHT, padx=20)

        self.log = Text(self, height=8)
        self.log.pack(fill=BOTH, expand=True, padx=10, pady=5)

    # ================= TABS =================
    def _tab_video(self, nb):
        tab = Frame(nb); nb.add(tab, text="Video")
        Label(tab, text="Codec").grid(row=0,column=0,sticky=W)
        ttk.Combobox(tab, values=["hevc_vaapi","h264_vaapi"], textvariable=self.video_codec).grid(row=0,column=1)
        Label(tab, text="Quality (QP)").grid(row=1,column=0,sticky=W)
        Scale(tab, from_=18, to=32, orient=HORIZONTAL, variable=self.qp).grid(row=1,column=1)

    def _tab_audio(self, nb):
        tab = Frame(nb); nb.add(tab, text="Audio")
        Label(tab, text="Audio Codec").grid(row=0,column=0,sticky=W)
        ttk.Combobox(tab, values=["copy","aac","opus"], textvariable=self.audio_codec).grid(row=0,column=1)

    def _tab_tools(self, nb):
        tab = Frame(nb); nb.add(tab, text="Tools")

        Label(tab, text="Delete files containing").grid(row=0,column=0,sticky=W)
        Entry(tab, textvariable=self.delete_name).grid(row=0,column=1)
        Button(tab, text="Delete", command=self.delete_by_name).grid(row=0,column=2)

        Label(tab, text="Delete files NOT containing").grid(row=1,column=0,sticky=W)
        Entry(tab, textvariable=self.delete_not_name).grid(row=1,column=1)
        Button(tab, text="Delete", command=self.delete_not_by_name).grid(row=1,column=2)

        Label(tab, text="Delete by extension").grid(row=2,column=0,sticky=W)
        Entry(tab, textvariable=self.delete_ext).grid(row=2,column=1)
        Button(tab, text="Delete", command=self.delete_by_ext).grid(row=2,column=2)

        Label(tab, text="Rename (remover texto)").grid(row=3,column=0,sticky=W)
        Entry(tab, textvariable=self.rename_remove).grid(row=3,column=1)
        Button(tab, text="Rename", command=self.rename_remove_text).grid(row=3,column=2)

        Checkbutton(tab, text="Renomear também pastas",
                    variable=self.rename_folders).grid(row=4,column=1,sticky=W,pady=5)

    def _tab_files(self, nb):
        tab = Frame(nb); nb.add(tab, text="Arquivos")

        self.files_canvas = Canvas(tab)
        scroll = ttk.Scrollbar(tab, orient=VERTICAL, command=self.files_canvas.yview)
        self.files_box = Frame(self.files_canvas)

        self.files_box.bind(
            "<Configure>",
            lambda e: self.files_canvas.configure(scrollregion=self.files_canvas.bbox("all"))
        )

        self.files_canvas.create_window((0,0), window=self.files_box, anchor="nw")
        self.files_canvas.configure(yscrollcommand=scroll.set)

        self.files_canvas.pack(side=LEFT, fill=BOTH, expand=True)
        scroll.pack(side=RIGHT, fill=Y)

        # Função específica para rolagem na aba Arquivos
        def _on_mousewheel_files(event):
            # Verifica se o mouse está sobre a aba Arquivos
            x, y = self.winfo_pointerxy()
            widget = self.winfo_containing(x, y)
            
            # Verifica se o widget está dentro da aba Arquivos
            while widget and widget != tab and widget.master:
                widget = widget.master
            
            if widget == tab:  # Mouse está sobre a aba Arquivos
                if event.num == 4 or (hasattr(event, 'delta') and event.delta > 0):
                    self.files_canvas.yview_scroll(-1, "units")
                elif event.num == 5 or (hasattr(event, 'delta') and event.delta < 0):
                    self.files_canvas.yview_scroll(1, "units")

        # Adiciona bindings específicos para a aba Arquivos
        tab.bind("<Enter>", lambda e: self._bind_files_scroll(_on_mousewheel_files))
        tab.bind("<Leave>", lambda e: self._unbind_files_scroll(_on_mousewheel_files))

    def _bind_files_scroll(self, handler):
        """Ativa o scroll para a aba Arquivos"""
        self.bind_all("<MouseWheel>", handler, add='+')
        self.bind_all("<Button-4>", handler, add='+')
        self.bind_all("<Button-5>", handler, add='+')

    def _unbind_files_scroll(self, handler):
        """Desativa o scroll para a aba Arquivos"""
        self.unbind_all("<MouseWheel>")
        self.unbind_all("<Button-4>")
        self.unbind_all("<Button-5>")
        
        # Reativa o scroll principal
        def _on_mousewheel_main(event):
            if event.num == 4 or (hasattr(event, 'delta') and event.delta > 0):
                self.canvas.yview_scroll(-1, "units")
            elif event.num == 5 or (hasattr(event, 'delta') and event.delta < 0):
                self.canvas.yview_scroll(1, "units")
        
        self.bind_all("<MouseWheel>", _on_mousewheel_main)
        self.bind_all("<Button-4>", _on_mousewheel_main)
        self.bind_all("<Button-5>", _on_mousewheel_main)

    # ================= LIST =================
    def clipboard_copy(self, text):
        self.clipboard_clear()
        self.clipboard_append(text)

    def pick_source(self):
        path = filedialog.askdirectory()
        if path:
            self.source_dir.set(path)
            self.scan_and_list()

    def scan_and_list(self):
        self.clear_list()
        for root,_,files in os.walk(self.source_dir.get()):
            for f in files:
                p = Path(root)/f
                if p.suffix.lower() in VIDEO_EXTS and str(p) not in self.converted_set:
                    self.add_item(p)

        self.count_lbl.config(text=f"{len(self.video_items)} arquivos")
        self.canvas.update_idletasks()
        self.canvas.yview_moveto(0)
        self._refresh_files_tab()

    def add_item(self, path):
        var_convert = BooleanVar(value=True)
        var_delete = BooleanVar(value=True)

        frame = Frame(self.list_frame); frame.pack(fill=X, pady=4)

        Checkbutton(frame, variable=var_convert).grid(row=0,column=0)
        Label(frame, text="Excluir:").grid(row=0,column=1)
        Checkbutton(frame, variable=var_delete).grid(row=0,column=2)

        Label(frame, text=path.name, width=35, anchor=W).grid(row=0,column=3,sticky=W)
        Button(frame, text="📂", command=lambda p=path.parent: open_folder(p)).grid(row=0,column=4,padx=5)
        Label(frame, text=str(path.parent), fg="gray").grid(row=1,column=3,columnspan=2,sticky=W)

        orig = path.stat().st_size
        Label(frame, text=sizeof_fmt(orig), width=12).grid(row=0,column=5)

        lbl_conv = Label(frame, text="-", width=12)
        lbl_conv.grid(row=0,column=6)

        pb = ttk.Progressbar(frame, length=150)
        pb.grid(row=0,column=7,padx=5)

        self.video_items.append({
            "path": path,
            "var": var_convert,
            "var_delete": var_delete,
            "pb": pb,
            "orig": orig,
            "lbl_conv": lbl_conv
        })

    def _refresh_files_tab(self):
        for w in self.files_box.winfo_children():
            w.destroy()
        for item in self.video_items:
            full = str(item["path"])
            f = Frame(self.files_box); f.pack(fill=X, pady=2)
            Label(f, text=full, anchor=W).pack(side=LEFT, fill=X, expand=True)
            Button(f, text="📋", command=lambda p=full:self.clipboard_copy(p)).pack(side=RIGHT)

    def clear_list(self):
        for w in self.list_frame.winfo_children():
            w.destroy()
        self.video_items.clear()
        self.count_lbl.config(text="0 arquivos")

    def toggle_all(self, state):
        for i in self.video_items:
            i["var"].set(state)

    def toggle_delete_all(self, state):
        for i in self.video_items:
            i["var_delete"].set(state)

    # ================= TOOLS =================
    def delete_by_name(self):
        txt = self.delete_name.get()
        if not txt: return
        for root,_,files in os.walk(self.source_dir.get()):
            for f in files:
                if txt in f:
                    Path(root,f).unlink()
        self.scan_and_list()

    def delete_not_by_name(self):
        txt = self.delete_not_name.get()
        if not txt: return
        for root,_,files in os.walk(self.source_dir.get()):
            for f in files:
                if txt not in f:
                    Path(root,f).unlink()
        self.scan_and_list()

    def delete_by_ext(self):
        ext = self.delete_ext.get()
        if not ext.startswith("."):
            ext = "." + ext
        for root,_,files in os.walk(self.source_dir.get()):
            for f in files:
                if Path(f).suffix == ext:
                    Path(root,f).unlink()
        self.scan_and_list()

    def rename_remove_text(self):
        txt = self.rename_remove.get()
        if not txt: return
        for root,_,files in os.walk(self.source_dir.get()):
            for f in files:
                if txt in f:
                    old = Path(root)/f
                    new = old.with_name(f.replace(txt,""))
                    if not new.exists():
                        old.rename(new)
        self.scan_and_list()

    # ================= CONVERSION =================
    def start(self):
        self.stop_flag.clear()
        threading.Thread(target=self.convert, daemon=True).start()

    def stop(self):
        self.stop_flag.set()
        if self.current_process:
            self.current_process.terminate()

    def convert(self):
        for i in self.video_items:
            if not i["var"].get(): continue
            if self.stop_flag.is_set(): break

            src = i["path"]
            out = src.with_stem(src.stem+"(1)").with_suffix(".mp4")

            cmd = [
                "ffmpeg","-y",
                "-hwaccel",self.hwaccel.get(),
                "-hwaccel_device",self.device.get(),
                "-i",str(src),
                "-vf",self.vf_extra.get(),
                "-c:v",self.video_codec.get(),
                "-qp",str(self.qp.get()),
                "-c:a",self.audio_codec.get(),
                str(out)
            ]

            self.current_process = subprocess.Popen(cmd, stderr=subprocess.PIPE, text=True)
            self.current_process.wait()

            if out.exists():
                self.converted_set.add(str(src))
                self._save_state()
                if i["var_delete"].get():
                    src.unlink(missing_ok=True)

        if not self.stop_flag.is_set():
            messagebox.showinfo("Finalizado","Conversão concluída")

if __name__ == "__main__":
    HandBrakeLikeApp().mainloop()