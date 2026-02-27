import os
import subprocess
import threading
from pathlib import Path
from tkinter import *
from tkinter import filedialog, ttk, messagebox

VIDEO_EXTS = {'.mp4','.mkv','.avi','.mov','.flv','.wmv','.webm','.mpeg','.mpg','.m4v'}

class HandBrakeLikeApp(Tk):
    def __init__(self):
        super().__init__()
        self.title("Conversor de Vídeo – Estilo HandBrake (AMD VAAPI)")
        self.geometry("1100x760")

        self.stop_flag = threading.Event()
        self.current_process = None

        self.source_dir = StringVar()
        self.container = StringVar(value="mp4")
        self.video_codec = StringVar(value="hevc_vaapi")
        self.qp = IntVar(value=26)
        self.audio_codec = StringVar(value="copy")
        self.hwaccel = StringVar(value="vaapi")
        self.device = StringVar(value="/dev/dri/renderD128")
        self.vf_extra = StringVar(value="format=nv12,hwupload")
        self.delete_not_contains = StringVar()

        self.video_vars = []  # (Path, BooleanVar, Progressbar)
        self._build_ui()

    def _build_ui(self):
        top = Frame(self); top.pack(fill=X, padx=10, pady=5)
        Entry(top, textvariable=self.source_dir, width=70).pack(side=LEFT)
        Button(top, text="Browse", command=self.pick_source).pack(side=LEFT, padx=5)

        mid = Frame(self); mid.pack(fill=BOTH, expand=True, padx=10)
        self.canvas = Canvas(mid)
        self.scroll = ttk.Scrollbar(mid, orient=VERTICAL, command=self.canvas.yview)
        self.list_frame = Frame(self.canvas)
        self.list_frame.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.create_window((0,0), window=self.list_frame, anchor="nw")
        self.canvas.configure(yscrollcommand=self.scroll.set)
        self.canvas.pack(side=LEFT, fill=BOTH, expand=True)
        self.scroll.pack(side=RIGHT, fill=Y)

        btns = Frame(self); btns.pack(fill=X, padx=10, pady=5)
        Button(btns, text="Marcar todos", command=lambda:self.toggle_all(True)).pack(side=LEFT)
        Button(btns, text="Desmarcar todos", command=lambda:self.toggle_all(False)).pack(side=LEFT, padx=5)
        Button(btns, text="Limpar lista", command=self.clear_list).pack(side=LEFT, padx=20)
        Button(btns, text="Deletar selecionados", command=self.delete_selected).pack(side=LEFT)
        Button(btns, text="Deletar NÃO selecionados", command=self.delete_unselected).pack(side=LEFT, padx=5)
        Button(btns, text="Start", bg="#4CAF50", fg="white", command=self.start).pack(side=RIGHT, padx=10)
        Button(btns, text="Stop", bg="#E53935", fg="white", command=self.stop).pack(side=RIGHT)

        tools = LabelFrame(self, text="Tools"); tools.pack(fill=X, padx=10, pady=5)
        Label(tools, text="Deletar arquivos que NÃO contenham:").pack(side=LEFT)
        Entry(tools, textvariable=self.delete_not_contains, width=30).pack(side=LEFT, padx=5)
        Button(tools, text="Delete", command=self.delete_not_contains_text).pack(side=LEFT)

        self.log = Text(self, height=10); self.log.pack(fill=BOTH, expand=True, padx=10, pady=5)

    def pick_source(self):
        path = filedialog.askdirectory()
        if path:
            self.source_dir.set(path)
            self.scan_and_list()

    def scan_and_list(self):
        self.clear_list()
        for root,_,files in os.walk(self.source_dir.get()):
            for f in files:
                if Path(f).suffix.lower() in VIDEO_EXTS:
                    full = Path(root) / f
                    var = BooleanVar(value=True)
                    chk = Checkbutton(self.list_frame, text=str(full), variable=var)
                    chk.pack(anchor=W)
                    pb = ttk.Progressbar(self.list_frame, length=250, maximum=100)
                    pb.pack(anchor=W, padx=25, pady=2)
                    self.video_vars.append((full, var, pb))

    def clear_list(self):
        for w in self.list_frame.winfo_children():
            w.destroy()
        self.video_vars.clear()

    def toggle_all(self, state):
        for _,v,_ in self.video_vars:
            v.set(state)

    def log_msg(self, m):
        self.log.insert(END, m + "\n")
        self.log.see(END)

    def delete_selected(self):
        removed = 0
        for p,v,_ in list(self.video_vars):
            if v.get() and p.exists():
                p.unlink()
                removed += 1
        self.scan_and_list()
        self.log_msg(f"{removed} arquivos selecionados deletados")

    def delete_unselected(self):
        removed = 0
        for p,v,_ in list(self.video_vars):
            if not v.get() and p.exists():
                p.unlink()
                removed += 1
        self.scan_and_list()
        self.log_msg(f"{removed} arquivos NÃO selecionados deletados")

    def delete_not_contains_text(self):
        txt = self.delete_not_contains.get()
        if not txt:
            return
        removed = 0
        for root,_,files in os.walk(self.source_dir.get()):
            for f in files:
                if Path(f).suffix.lower() in VIDEO_EXTS and txt not in f:
                    Path(root, f).unlink()
                    removed += 1
        self.scan_and_list()
        self.log_msg(f"{removed} arquivos deletados pelo filtro")

    def start(self):
        self.stop_flag.clear()
        threading.Thread(target=self.convert, daemon=True).start()

    def stop(self):
        self.stop_flag.set()
        if self.current_process:
            self.current_process.terminate()
        self.log_msg("Conversão interrompida")

    def convert(self):
        selected = [(p,v,pb) for p,v,pb in self.video_vars if v.get()]
        for p,v,pb in selected:
            if self.stop_flag.is_set():
                break
            out = p.with_stem(p.stem + "_conv").with_suffix('.' + self.container.get())
            cmd = [
                'ffmpeg','-y',
                '-hwaccel', self.hwaccel.get(),
                '-hwaccel_device', self.device.get(),
                '-i', str(p),
                '-vf', self.vf_extra.get(),
                '-c:v', self.video_codec.get(),
                '-qp', str(self.qp.get()),
                '-c:a', self.audio_codec.get(),
                str(out)
            ]
            self.log_msg(f"Convertendo: {p.name}")
            self.current_process = subprocess.Popen(cmd, stderr=subprocess.PIPE, text=True)
            pb['value'] = 0
            for line in self.current_process.stderr:
                if self.stop_flag.is_set():
                    break
                if 'time=' in line and pb['value'] < 99:
                    pb['value'] += 1
            self.current_process.wait()
            pb['value'] = 100
        messagebox.showinfo("Finalizado","Processo concluído")

if __name__ == '__main__':
    HandBrakeLikeApp().mainloop()
