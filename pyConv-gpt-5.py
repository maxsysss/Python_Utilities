import os
import subprocess
import threading
import time
from pathlib import Path
from tkinter import *
from tkinter import filedialog, ttk, messagebox

VIDEO_EXTS = {'.mp4','.mkv','.avi','.mov','.flv','.wmv','.webm','.mpeg','.mpg','.m4v'}

class HandBrakeLikeApp(Tk):
    def __init__(self):
        super().__init__()
        self.title("Conversor de Vídeo – Estilo HandBrake (AMD VAAPI)")
        self.geometry("1100x780")

        self.source_dir = StringVar()
        self.container = StringVar(value="mp4")
        self.video_codec = StringVar(value="hevc_vaapi")
        self.qp = IntVar(value=26)
        self.scale = StringVar(value="same")
        self.audio_codec = StringVar(value="copy")
        self.hwaccel = StringVar(value="vaapi")
        self.device = StringVar(value="/dev/dri/renderD128")
        self.vf_extra = StringVar(value="format=nv12,hwupload")

        self.delete_name = StringVar()
        self.delete_not_name = StringVar()
        self.delete_ext = StringVar()

        self.video_vars = []

        # === CONTROLE ===
        self.stop_event = threading.Event()
        self.current_process = None

        self._build_ui()

    # ================= UI =================
    def _build_ui(self):
        top = Frame(self); top.pack(fill=X, padx=10, pady=5)
        Label(top, text="Origem", font=('Arial',10,'bold')).pack(side=LEFT)
        Entry(top, textvariable=self.source_dir, width=70).pack(side=LEFT, padx=5)
        Button(top, text="Browse", command=self.pick_source).pack(side=LEFT)
        Button(top, text="Open", command=lambda: self.open_path(self.source_dir.get())).pack(side=LEFT, padx=5)

        nb = ttk.Notebook(self)
        nb.pack(fill=BOTH, expand=True, padx=10, pady=5)

        self._tab_video(nb)
        self._tab_audio(nb)
        self._tab_tools(nb)

        # ==== FILE LIST ====
        files_box = Frame(self)
        files_box.pack(fill=BOTH, expand=True, padx=10)

        Label(files_box, text="Arquivos encontrados", font=('Arial',10,'bold')).pack(anchor=W)

        canvas = Canvas(files_box)
        scroll = Scrollbar(files_box, orient=VERTICAL, command=canvas.yview)
        self.list_frame = Frame(canvas)

        self.list_frame.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0,0), window=self.list_frame, anchor="nw")
        canvas.configure(yscrollcommand=scroll.set)

        canvas.pack(side=LEFT, fill=BOTH, expand=True)
        scroll.pack(side=RIGHT, fill=Y)

        bottom = Frame(self); bottom.pack(fill=X, padx=10, pady=5)
        Button(bottom, text="Start Encode", bg="#4CAF50", fg="white", command=self.start).pack(side=LEFT)
        Button(bottom, text="Stop", bg="#f44336", fg="white", command=self.stop).pack(side=LEFT, padx=5)

        self.progress = ttk.Progressbar(bottom, length=300)
        self.progress.pack(side=LEFT, padx=10)

        self.file_progress = ttk.Progressbar(bottom, length=300)
        self.file_progress.pack(side=LEFT, padx=10)

        self.time_lbl = Label(bottom, text="Elapsed: 0s")
        self.time_lbl.pack(side=LEFT)

        self.log = Text(self, height=8)
        self.log.pack(fill=BOTH, expand=True, padx=10, pady=5)

    def _tab_video(self, nb):
        tab = Frame(nb); nb.add(tab, text="Video")
        Label(tab, text="Codec").grid(row=0,column=0,sticky=W)
        ttk.Combobox(tab, values=["hevc_vaapi","h264_vaapi"], textvariable=self.video_codec).grid(row=0,column=1)
        Label(tab, text="Quality (QP)").grid(row=1,column=0,sticky=W)
        Scale(tab, from_=18, to=32, orient=HORIZONTAL, variable=self.qp).grid(row=1,column=1)
        Label(tab, text="Resolution").grid(row=2,column=0,sticky=W)
        ttk.Combobox(tab, values=["same","1920x1080","1280x720"], textvariable=self.scale).grid(row=2,column=1)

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

    # ================= LOGIC =================
    def pick_source(self):
        path = filedialog.askdirectory()
        if not path:
            return
        self.source_dir.set(path)
        self.scan_and_list()

    def scan_and_list(self):
        for w in self.list_frame.winfo_children():
            w.destroy()
        self.video_vars.clear()

        for root,_,files in os.walk(self.source_dir.get()):
            for f in files:
                p = Path(root)/f
                if p.suffix.lower() in VIDEO_EXTS:
                    var = BooleanVar(value=True)
                    Checkbutton(self.list_frame, text=str(p), variable=var, anchor='w').pack(fill=X, anchor=W)
                    self.video_vars.append((p, var))

        self.log_msg(f"{len(self.video_vars)} vídeos encontrados")

    def start(self):
        self.stop_event.clear()
        threading.Thread(target=self.convert, daemon=True).start()

    def stop(self):
        self.stop_event.set()
        if self.current_process:
            self.current_process.terminate()
        self.log_msg("Conversão interrompida pelo usuário")

    def convert(self):
        selected = [p for p,v in self.video_vars if v.get()]
        if not selected:
            messagebox.showwarning("Nada selecionado","Nenhum vídeo marcado")
            return

        start = time.time()
        total = len(selected)

        for i,src in enumerate(selected,1):
            if self.stop_event.is_set():
                break

            self.file_progress['value'] = 0

            out = src.with_stem(src.stem+"(1)").with_suffix('.'+self.container.get())
            vf = self.vf_extra.get()
            if self.scale.get() != "same":
                vf = f"scale={self.scale.get().replace('x',':')},{vf}"

            cmd = [
                "ffmpeg","-y",
                "-hwaccel",self.hwaccel.get(),
                "-hwaccel_device",self.device.get(),
                "-i",str(src),
                "-vf",vf,
                "-c:v",self.video_codec.get(),
                "-qp",str(self.qp.get()),
                "-c:a",self.audio_codec.get(),
                str(out)
            ]

            self.log_msg(f"[{i}/{total}] {src.name}")
            self.current_process = subprocess.Popen(cmd, stderr=subprocess.PIPE, text=True)

            while True:
                if self.stop_event.is_set():
                    self.current_process.terminate()
                    return
                if self.current_process.poll() is not None:
                    break
                self.file_progress.step(1)
                self.update_idletasks()
                time.sleep(0.1)

            self.file_progress['value'] = 100
            self.progress['value'] = (i/total)*100
            self.time_lbl.config(text=f"Elapsed: {int(time.time()-start)}s")

        if not self.stop_event.is_set():
            messagebox.showinfo("Done","Conversão finalizada")

    # ==== TOOLS ====
    def delete_by_name(self):
        txt = self.delete_name.get()
        for root,_,files in os.walk(self.source_dir.get()):
            for f in files:
                if txt and txt in f:
                    os.remove(Path(root)/f)
        self.log_msg("Delete by name done")

    def delete_not_by_name(self):
        txt = self.delete_not_name.get()
        for root,_,files in os.walk(self.source_dir.get()):
            for f in files:
                if txt and txt not in f:
                    os.remove(Path(root)/f)
        self.log_msg("Delete NOT containing done")

    def delete_by_ext(self):
        ext = self.delete_ext.get()
        if not ext.startswith('.'):
            ext = '.'+ext
        for root,_,files in os.walk(self.source_dir.get()):
            for f in files:
                if Path(f).suffix == ext:
                    os.remove(Path(root)/f)
        self.log_msg("Delete by extension done")

    def open_path(self, p):
        if p and os.path.exists(p):
            subprocess.Popen(["xdg-open", p])

    def log_msg(self, m):
        self.log.insert(END, m+"\n")
        self.log.see(END)

if __name__ == "__main__":
    HandBrakeLikeApp().mainloop()
