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

class HandBrakeLikeApp(Tk):
    def __init__(self):
        super().__init__()

        script_name = Path(sys.argv[0]).name
        self.title(f"{script_name} – Conversor de Vídeo – Estilo HandBrake (AMD VAAPI)")
        self.geometry("1350x900")

        self.source_dir = StringVar()
        self.container = StringVar(value="mp4")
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
        self.show_converted = BooleanVar(value=False)  # NOVO: para mostrar arquivos convertidos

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

    def clear_state(self):  # NOVO: método para limpar estado
        """Limpa o histórico de arquivos convertidos"""
        self.converted_set.clear()
        if Path(STATE_FILE).exists():
            Path(STATE_FILE).unlink()
        self.log_msg("Estado limpo. Todos os arquivos serão mostrados novamente.")
        self.scan_and_list()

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

        box = Frame(self); box.pack(fill=BOTH, expand=True, padx=10)
        self.canvas = Canvas(box)
        scroll = ttk.Scrollbar(box, orient=VERTICAL, command=self.canvas.yview)
        self.list_frame = Frame(self.canvas)

        self.list_frame.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.create_window((0,0), window=self.list_frame, anchor="nw")
        self.canvas.configure(yscrollcommand=scroll.set)

        self.canvas.pack(side=LEFT, fill=BOTH, expand=True)
        scroll.pack(side=RIGHT, fill=Y)

        # Scroll com mouse
        self.canvas.bind_all("<Button-4>", lambda e: self.canvas.yview_scroll(-1, "units"))
        self.canvas.bind_all("<Button-5>", lambda e: self.canvas.yview_scroll(1, "units"))

        btns = Frame(self); btns.pack(fill=X, padx=10, pady=5)

        # Botões para marcar/desmarcar todos para conversão
        Button(btns, text="Marcar todos", command=lambda:self.toggle_all(True)).pack(side=LEFT)
        Button(btns, text="Desmarcar todos", command=lambda:self.toggle_all(False)).pack(side=LEFT, padx=5)
        
        # Botões para marcar/desmarcar todos para exclusão
        Button(btns, text="✓ Todos Excluir", command=lambda:self.toggle_delete_all(True)).pack(side=LEFT, padx=15)
        Button(btns, text="✗ Nenhum Excluir", command=lambda:self.toggle_delete_all(False)).pack(side=LEFT, padx=5)
        
        Button(btns, text="Limpar lista", command=self.clear_list).pack(side=LEFT, padx=15)
        
        # NOVO: Botão para limpar estado
        Button(btns, text="Limpar Estado", bg="#FF9800", fg="white", 
               command=self.clear_state).pack(side=LEFT, padx=10)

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

        Checkbutton(
            tab,
            text="Renomear também pastas",
            variable=self.rename_folders
        ).grid(row=4,column=1,sticky=W,pady=5)
        
        # NOVO: Checkbox para mostrar arquivos já convertidos
        Checkbutton(
            tab,
            text="Mostrar arquivos já convertidos",
            variable=self.show_converted,
            command=self.scan_and_list
        ).grid(row=5, column=1, sticky=W, pady=5)

    def _tab_files(self, nb):
        tab = Frame(nb); nb.add(tab, text="Arquivos")

        canvas = Canvas(tab)
        scroll = ttk.Scrollbar(tab, orient=VERTICAL, command=canvas.yview)
        self.files_box = Frame(canvas)

        self.files_box.bind(
            "<Configure>",
            lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
        )

        canvas.create_window((0,0), window=self.files_box, anchor="nw")
        canvas.configure(yscrollcommand=scroll.set)

        canvas.pack(side=LEFT, fill=BOTH, expand=True)
        scroll.pack(side=RIGHT, fill=Y)

        canvas.bind_all("<Button-4>", lambda e: canvas.yview_scroll(-1, "units"))
        canvas.bind_all("<Button-5>", lambda e: canvas.yview_scroll(1, "units"))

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
                if p.suffix.lower() in VIDEO_EXTS and "(1)" not in p.stem:
                    # MODIFICADO: Verificar se deve mostrar o arquivo
                    if self.show_converted.get() or str(p) not in self.converted_set:
                        self.add_item(p)
        self.count_lbl.config(text=f"{len(self.video_items)} arquivos")
        
        # Atualizar aba de arquivos
        self._refresh_files_tab()
        
        # Rolar para o topo
        self.canvas.update_idletasks()
        self.canvas.yview_moveto(0)

    def add_item(self, path):
        var_convert = BooleanVar(value=True)
        var_delete = BooleanVar(value=True)
        
        # Se o arquivo já foi convertido, desmarcar por padrão
        if str(path) in self.converted_set:
            var_convert.set(False)
        
        frame = Frame(self.list_frame); frame.pack(fill=X, anchor=W, pady=4)

        # Checkbox para conversão
        Checkbutton(frame, variable=var_convert).grid(row=0,column=0,sticky=W, padx=2)
        
        # Checkbox para exclusão
        Label(frame, text="Excluir:").grid(row=0,column=1,sticky=W, padx=2)
        Checkbutton(frame, variable=var_delete).grid(row=0,column=2,sticky=W, padx=2)
        
        # Destacar arquivos já convertidos
        if str(path) in self.converted_set:
            Label(frame, text=path.name, width=35, anchor=W, fg="gray").grid(row=0,column=3,sticky=W)
            Label(frame, text="(já convertido)", fg="green", font=("Arial", 8)).grid(row=0,column=4,padx=5)
        else:
            Label(frame, text=path.name, width=35, anchor=W).grid(row=0,column=3,sticky=W)
            Button(frame, text="📂", command=lambda p=path.parent: open_folder(p)).grid(row=0,column=5,padx=5)

        Label(frame, text=str(path.parent), fg="gray").grid(row=1,column=3,columnspan=3,sticky=W)

        orig = path.stat().st_size
        Label(frame, text=sizeof_fmt(orig), width=12).grid(row=0,column=6)

        lbl_conv = Label(frame, text="-", width=12)
        lbl_conv.grid(row=0,column=7)

        pb = ttk.Progressbar(frame, length=150)
        pb.grid(row=0,column=8,padx=5)

        self.video_items.append({
            "path": path,
            "var": var_convert,
            "var_delete": var_delete,
            "pb": pb,
            "orig": orig,
            "lbl_conv": lbl_conv,
            "already_converted": str(path) in self.converted_set  # Flag para arquivos já convertidos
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
        
        # Limpar aba de arquivos
        self._refresh_files_tab()

    def toggle_all(self, state):
        # Marcar/desmarcar todos para conversão (apenas os não convertidos)
        for i in self.video_items:
            if not i.get("already_converted", False):  # Não marcar os já convertidos
                i["var"].set(state)
    
    def toggle_delete_all(self, state):
        # Marcar/desmarcar todos para exclusão
        for i in self.video_items:
            i["var_delete"].set(state)

    def log_msg(self, msg):
        self.log.insert(END, msg+"\n")
        self.log.see(END)

    # ================= TOOLS =================
    def delete_by_name(self):
        txt = self.delete_name.get()
        if not txt: return
        count = 0
        for root,_,files in os.walk(self.source_dir.get()):
            for f in files:
                if txt in f:
                    Path(root,f).unlink()
                    count += 1
        self.log_msg(f"Delete by name: {count} arquivos removidos")
        self.scan_and_list()

    def delete_not_by_name(self):
        txt = self.delete_not_name.get()
        if not txt: return
        count = 0
        for root,_,files in os.walk(self.source_dir.get()):
            for f in files:
                if txt not in f:
                    Path(root,f).unlink()
                    count += 1
        self.log_msg(f"Delete NOT containing: {count} arquivos removidos")
        self.scan_and_list()

    def delete_by_ext(self):
        ext = self.delete_ext.get()
        if not ext.startswith("."):
            ext = "."+ext
        count = 0
        for root,_,files in os.walk(self.source_dir.get()):
            for f in files:
                if Path(f).suffix == ext:
                    Path(root,f).unlink()
                    count += 1
        self.log_msg(f"Delete by extension ({ext}): {count} arquivos removidos")
        self.scan_and_list()

    def rename_remove_text(self):
        txt = self.rename_remove.get()
        if not txt:
            return

        renamed_files = 0
        renamed_dirs = 0

        for root, _, files in os.walk(self.source_dir.get()):
            for f in files:
                if txt in f:
                    old = Path(root)/f
                    new = old.with_name(f.replace(txt, ""))
                    if not new.exists():
                        old.rename(new)
                        renamed_files += 1

        if self.rename_folders.get():
            for root, dirs, _ in os.walk(self.source_dir.get(), topdown=False):
                for d in dirs:
                    if txt in d:
                        old_dir = Path(root)/d
                        new_dir = Path(root)/d.replace(txt, "")
                        if not new_dir.exists():
                            old_dir.rename(new_dir)
                            renamed_dirs += 1

        self.log_msg(
            f"Renomeados: {renamed_files} arquivos, {renamed_dirs} pastas"
        )
        self.scan_and_list()

    # ================= CONVERSION =================
    def start(self):
        self.stop_flag.clear()
        threading.Thread(target=self.convert, daemon=True).start()

    def stop(self):
        self.stop_flag.set()
        if self.current_process:
            self.current_process.terminate()
        self.log_msg("Conversão interrompida")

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

            self.log_msg(f"Convertendo: {src.name}")
            i["pb"]["value"] = 0
            i["lbl_conv"].config(text="-")
            
            self.current_process = subprocess.Popen(cmd, stderr=subprocess.PIPE, text=True, bufsize=1)

            for _ in self.current_process.stderr:
                if self.stop_flag.is_set(): break
                if i["pb"]["value"] < 99:
                    i["pb"]["value"] += 1
                self.update_idletasks()

            self.current_process.wait()
            i["pb"]["value"] = 100

            if out.exists():
                conv = out.stat().st_size
                i["lbl_conv"].config(text=sizeof_fmt(conv))
                saved = i["orig"] - conv
                if saved > 0:
                    self.total_saved += saved
                    self.saved_lbl.config(
                        text=f"Espaço economizado: {sizeof_fmt(self.total_saved)}"
                    )
                
                # Salvar estado da conversão
                self.converted_set.add(str(src))
                self._save_state()
                
                # EXCLUIR ARQUIVO ORIGINAL APÓS CONVERSÃO BEM-SUCEDIDA
                if i["var_delete"].get():
                    try:
                        src.unlink(missing_ok=True)
                        self.log_msg(f"Excluído: {src.name}")
                    except Exception as e:
                        self.log_msg(f"Erro ao excluir {src.name}: {e}")
                else:
                    self.log_msg(f"Preservado: {src.name} (exclusão não marcada)")

        if not self.stop_flag.is_set():
            messagebox.showinfo("Finalizado","Conversão concluída")
            self.scan_and_list()

if __name__ == "__main__":
    HandBrakeLikeApp().mainloop()