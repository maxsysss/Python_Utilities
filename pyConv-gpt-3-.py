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
        self.geometry("1050x720")

        self.source_dir = StringVar()
        self.container = StringVar(value="mp4")
        self.video_codec = StringVar(value="hevc_vaapi")
        self.qp = IntVar(value=26)
        self.framerate = StringVar(value="same")
        self.scale = StringVar(value="same")
        self.audio_codec = StringVar(value="copy")
        self.hwaccel = StringVar(value="vaapi")
        self.device = StringVar(value="/dev/dri/renderD128")
        self.vf_extra = StringVar(value="format=nv12,hwupload")
        self.delete_name = StringVar()
        self.delete_ext = StringVar()

        self._build_ui()

    # ================= UI =================
    def _build_ui(self):
        top = Frame(self); top.pack(fill=X, padx=10, pady=5)
        Label(top, text="Origem (Source)", font=('Arial',10,'bold')).pack(side=LEFT)
        Entry(top, textvariable=self.source_dir, width=70).pack(side=LEFT, padx=5)
        Button(top, text="Browse", command=self.pick_source).pack(side=LEFT)
        Button(top, text="Open", command=lambda: self.open_path(self.source_dir.get())).pack(side=LEFT, padx=5)

        nb = ttk.Notebook(self)
        nb.pack(fill=BOTH, expand=True, padx=10, pady=5)

        self._tab_summary(nb)
        self._tab_video(nb)
        self._tab_audio(nb)
        self._tab_tools(nb)

        bottom = Frame(self); bottom.pack(fill=X, padx=10, pady=5)
        Button(bottom, text="Start Encode", bg="#4CAF50", fg="white", command=self.start).pack(side=LEFT)
        Button(bottom, text="Scan", command=self.count_files).pack(side=LEFT, padx=5)
        self.stats = Label(bottom, text=""); self.stats.pack(side=LEFT, padx=10)

        self.progress = ttk.Progressbar(self, length=800)
        self.progress.pack(pady=5)
        self.time_lbl = Label(self, text="Elapsed: 0s")
        self.time_lbl.pack()

        self.log = Text(self, height=12)
        self.log.pack(fill=BOTH, expand=True, padx=10, pady=5)

    def _tab_summary(self, nb):
        tab = Frame(nb); nb.add(tab, text="Summary")
        Label(tab, text="Output Container").grid(row=0, column=0, sticky=W)
        ttk.Combobox(tab, values=["mp4","mkv"], textvariable=self.container, width=10).grid(row=0,column=1)
        Label(tab, text="Hardware Encoder").grid(row=1, column=0, sticky=W)
        ttk.Combobox(tab, values=["hevc_vaapi","h264_vaapi"], textvariable=self.video_codec).grid(row=1,column=1)

    def _tab_video(self, nb):
        tab = Frame(nb); nb.add(tab, text="Video")
        Label(tab, text="Quality (QP)").grid(row=0,column=0,sticky=W)
        Scale(tab, from_=18, to=32, orient=HORIZONTAL, variable=self.qp).grid(row=0,column=1,sticky=W)
        Label(tab, text="Framerate").grid(row=1,column=0,sticky=W)
        ttk.Combobox(tab, values=["same","24","30","60"], textvariable=self.framerate).grid(row=1,column=1)
        Label(tab, text="Resolution").grid(row=2,column=0,sticky=W)
        ttk.Combobox(tab, values=["same","1920x1080","1280x720"], textvariable=self.scale).grid(row=2,column=1)
        Label(tab, text="Extra VAAPI Filter").grid(row=3,column=0,sticky=W)
        Entry(tab, textvariable=self.vf_extra, width=40).grid(row=3,column=1,sticky=W)

    def _tab_audio(self, nb):
        tab = Frame(nb); nb.add(tab, text="Audio")
        Label(tab, text="Audio Codec").grid(row=0,column=0,sticky=W)
        ttk.Combobox(tab, values=["copy","aac","opus"], textvariable=self.audio_codec).grid(row=0,column=1)

    def _tab_tools(self, nb):
        tab = Frame(nb); nb.add(tab, text="Tools")
        Label(tab, text="Delete files containing").grid(row=0,column=0,sticky=W)
        Entry(tab, textvariable=self.delete_name).grid(row=0,column=1)
        Button(tab, text="Delete", command=self.delete_by_name).grid(row=0,column=2)
        Label(tab, text="Delete by extension").grid(row=1,column=0,sticky=W)
        Entry(tab, textvariable=self.delete_ext).grid(row=1,column=1)
        Button(tab, text="Delete", command=self.delete_by_ext).grid(row=1,column=2)

    # ================= LÓGICA =================
    def pick_source(self):
        path = filedialog.askdirectory()
        if path:
            self.source_dir.set(path)
            self.scan_and_list()

    def scan_and_list(self):
        vids = self.scan_videos()
        self.log_msg(f"Scan automático: {len(vids)} vídeos encontrados")

    def open_path(self, p):
        if p and os.path.exists(p):
            subprocess.Popen(["xdg-open", p])

    def log_msg(self, m):
        self.log.insert(END, m + "\n")
        self.log.see(END)

    def scan_videos(self):
        vids = []
        for root,_,files in os.walk(self.source_dir.get()):
            for f in files:
                if Path(f).suffix.lower() in VIDEO_EXTS:
                    vids.append(Path(root)/f)
        return vids

    def count_files(self):
        total = ones = 0; exts = {}
        for root,_,files in os.walk(self.source_dir.get()):
            for f in files:
                p = Path(f)
                exts[p.suffix] = exts.get(p.suffix,0)+1
                if p.suffix.lower() in VIDEO_EXTS:
                    total += 1
                    if "(1)" in p.stem:
                        ones += 1
        self.stats.config(text=f"Videos: {total} | (1): {ones} | Files: {exts}")

    def delete_by_name(self):
        for root,_,files in os.walk(self.source_dir.get()):
            for f in files:
                if self.delete_name.get() and self.delete_name.get() in f:
                    os.remove(Path(root)/f)
        self.log_msg("Delete by name completed")

    def delete_by_ext(self):
        ext = self.delete_ext.get()
        if not ext.startswith('.'):
            ext = '.' + ext
        for root,_,files in os.walk(self.source_dir.get()):
            for f in files:
                if Path(f).suffix == ext:
                    os.remove(Path(root)/f)
        self.log_msg("Delete by extension completed")

    def start(self):
        threading.Thread(target=self.convert, daemon=True).start()

    def convert(self):
        videos = self.scan_videos()
        total = len(videos)
        start_all = time.time()

        for i,v in enumerate(videos,1):
            out = v.with_stem(v.stem+"(1)").with_suffix('.'+self.container.get())
            vf = self.vf_extra.get()

            if self.scale.get() != 'same':
                vf = f"scale={self.scale.get().replace('x',':')},{vf}"

            cmd = [
                'ffmpeg','-y',
                '-hwaccel', self.hwaccel.get(),
                '-hwaccel_device', self.device.get(),
                '-i', str(v),
                '-vf', vf,
                '-c:v', self.video_codec.get(),
                '-qp', str(self.qp.get())
            ]

            if self.audio_codec.get() == 'copy':
                cmd += ['-c:a','copy']
            else:
                cmd += ['-c:a', self.audio_codec.get()]

            cmd.append(str(out))

            self.log_msg(f"[{i}/{total}] {v.name}")
            subprocess.run(cmd)

            self.progress['value'] = (i/total)*100
            self.time_lbl.config(text=f"Elapsed: {int(time.time()-start_all)}s")

        messagebox.showinfo("Done","Encoding finished")

if __name__ == '__main__':
    HandBrakeLikeApp().mainloop()
