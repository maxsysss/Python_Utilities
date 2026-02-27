import os
import subprocess
import threading
import time
from pathlib import Path
from tkinter import *
from tkinter import filedialog, ttk, messagebox

VIDEO_EXTS = {'.mp4','.mkv','.avi','.mov','.flv','.wmv','.webm','.mpeg','.mpg','.m4v'}

class HandBrakeProApp(Tk):
    def __init__(self):
        super().__init__()
        self.title("HandBrake-like Pro – AMD VAAPI / FFmpeg")
        self.geometry("1200x780")

        # ===== STATE =====
        self.source_dir = StringVar()
        self.container = StringVar(value="mp4")
        self.video_codec = StringVar(value="hevc_vaapi")
        self.audio_codec = StringVar(value="copy")
        self.hwaccel = StringVar(value="vaapi")
        self.device = StringVar(value="/dev/dri/renderD128")
        self.qp = IntVar(value=26)
        self.framerate = StringVar(value="same")
        self.scale = StringVar(value="same")
        self.vf_extra = StringVar(value="format=nv12,hwupload")
        self.extra_args = StringVar()

        self.delete_name = StringVar()
        self.delete_not_name = StringVar()
        self.delete_ext = StringVar()

        self.video_items = []   # [(path, var)]
        self.queue = []
        self.stop_flag = False
        self.pause_flag = False

        self._ui()

    # ================= UI =================
    def _ui(self):
        top = Frame(self); top.pack(fill=X, padx=10, pady=5)
        Label(top, text="Source Folder", font=('Arial',10,'bold')).pack(side=LEFT)
        Entry(top, textvariable=self.source_dir, width=70).pack(side=LEFT, padx=5)
        Button(top, text="Browse", command=self.pick_source).pack(side=LEFT)
        Button(top, text="Open", command=lambda: self.open_path(self.source_dir.get())).pack(side=LEFT, padx=5)

        main = PanedWindow(self, orient=HORIZONTAL)
        main.pack(fill=BOTH, expand=True)

        # ==== FILE LIST ====
        left = Frame(main)
        main.add(left, width=400)

        Label(left, text="Discovered Videos", font=('Arial',10,'bold')).pack(anchor=W)
        canvas = Canvas(left)
        scroll = Scrollbar(left, orient=VERTICAL, command=canvas.yview)
        self.files_frame = Frame(canvas)
        self.files_frame.bind('<Configure>', lambda e: canvas.configure(scrollregion=canvas.bbox('all')))
        canvas.create_window((0,0), window=self.files_frame, anchor='nw')
        canvas.configure(yscrollcommand=scroll.set)
        canvas.pack(side=LEFT, fill=BOTH, expand=True)
        scroll.pack(side=RIGHT, fill=Y)

        Button(left, text="Scan", command=self.scan_and_list).pack(fill=X)
        Button(left, text="Add selected to queue", command=self.add_to_queue).pack(fill=X, pady=3)

        # ==== NOTEBOOK ====
        nb = ttk.Notebook(main)
        main.add(nb)

        self._tab_video(nb)
        self._tab_audio(nb)
        self._tab_presets(nb)
        self._tab_tools(nb)

        # ==== BOTTOM ====
        bottom = Frame(self); bottom.pack(fill=X, padx=10, pady=5)
        Button(bottom, text="Start", bg="#4CAF50", fg="white", command=self.start).pack(side=LEFT)
        Button(bottom, text="Pause", command=self.toggle_pause).pack(side=LEFT, padx=5)
        Button(bottom, text="Stop", command=self.stop).pack(side=LEFT)

        self.file_progress = ttk.Progressbar(bottom, length=300)
        self.file_progress.pack(side=LEFT, padx=10)
        self.total_progress = ttk.Progressbar(bottom, length=300)
        self.total_progress.pack(side=LEFT)

        self.time_lbl = Label(self, text="Elapsed: 0s")
        self.time_lbl.pack()

        self.log = Text(self, height=10)
        self.log.pack(fill=BOTH, expand=True, padx=10, pady=5)

    # ================= TABS =================
    def _tab_video(self, nb):
        tab = Frame(nb); nb.add(tab, text="Video")
        ttk.Label(tab, text="Codec").grid(row=0,column=0,sticky=W)
        ttk.Combobox(tab, textvariable=self.video_codec, values=[
            "hevc_vaapi","h264_vaapi","libx265","libx264"
        ]).grid(row=0,column=1)

        ttk.Label(tab, text="Quality (QP/CRF)").grid(row=1,column=0,sticky=W)
        Scale(tab, from_=18, to=32, orient=HORIZONTAL, variable=self.qp).grid(row=1,column=1,sticky=W)

        ttk.Label(tab, text="Framerate").grid(row=2,column=0,sticky=W)
        ttk.Combobox(tab, values=["same","24","30","60"], textvariable=self.framerate).grid(row=2,column=1)

        ttk.Label(tab, text="Resolution").grid(row=3,column=0,sticky=W)
        ttk.Combobox(tab, values=["same","1920x1080","1280x720"], textvariable=self.scale).grid(row=3,column=1)

        ttk.Label(tab, text="VAAPI Filter").grid(row=4,column=0,sticky=W)
        Entry(tab, textvariable=self.vf_extra, width=40).grid(row=4,column=1)

    def _tab_audio(self, nb):
        tab = Frame(nb); nb.add(tab, text="Audio")
        ttk.Label(tab, text="Audio Codec").grid(row=0,column=0,sticky=W)
        ttk.Combobox(tab, textvariable=self.audio_codec, values=["copy","aac","opus"]).grid(row=0,column=1)

    def _tab_presets(self, nb):
        tab = Frame(nb); nb.add(tab, text="FFmpeg Advanced")
        ttk.Label(tab, text="HWAccel").grid(row=0,column=0,sticky=W)
        Entry(tab, textvariable=self.hwaccel).grid(row=0,column=1)
        ttk.Label(tab, text="Device").grid(row=1,column=0,sticky=W)
        Entry(tab, textvariable=self.device).grid(row=1,column=1)
        ttk.Label(tab, text="Extra FFmpeg args").grid(row=2,column=0,sticky=W)
        Entry(tab, textvariable=self.extra_args, width=50).grid(row=2,column=1)

    def _tab_tools(self, nb):
        tab = Frame(nb); nb.add(tab, text="Tools")
        ttk.Label(tab, text="Delete files containing").grid(row=0,column=0,sticky=W)
        Entry(tab, textvariable=self.delete_name).grid(row=0,column=1)
        Button(tab, text="Delete", command=self.delete_by_name).grid(row=0,column=2)

        ttk.Label(tab, text="Delete files NOT containing").grid(row=1,column=0,sticky=W)
        Entry(tab, textvariable=self.delete_not_name).grid(row=1,column=1)
        Button(tab, text="Delete", command=self.delete_not_by_name).grid(row=1,column=2)

        ttk.Label(tab, text="Delete by extension").grid(row=2,column=0,sticky=W)
        Entry(tab, textvariable=self.delete_ext).grid(row=2,column=1)
        Button(tab, text="Delete", command=self.delete_by_ext).grid(row=2,column=2)

        Button(tab, text="Delete converted bigger than source", command=self.delete_bigger_converted).grid(row=3,column=0,columnspan=3,sticky=W)

    # ================= LOGIC =================
    def log_msg(self, m):
        self.log.insert(END, m+'\n'); self.log.see(END)

    def pick_source(self):
        self.source_dir.set(filedialog.askdirectory())

    def open_path(self, p):
        if p and os.path.exists(p): subprocess.Popen(["xdg-open", p])

    def scan_and_list(self):
        for w in self.files_frame.winfo_children(): w.destroy()
        self.video_items.clear()
        for root,_,files in os.walk(self.source_dir.get()):
            for f in files:
                if Path(f).suffix.lower() in VIDEO_EXTS:
                    var = BooleanVar(value=True)
                    chk = Checkbutton(self.files_frame, text=str(Path(root)/f), variable=var, anchor='w', justify=LEFT)
                    chk.pack(fill=X, anchor=W)
                    self.video_items.append((Path(root)/f, var))

    def add_to_queue(self):
        self.queue = [p for p,v in self.video_items if v.get()]
        self.log_msg(f"Added {len(self.queue)} files to queue")

    def toggle_pause(self):
        self.pause_flag = not self.pause_flag

    def stop(self):
        self.stop_flag = True

    def start(self):
        self.stop_flag = False
        threading.Thread(target=self.convert, daemon=True).start()

    def build_cmd(self, src, out):
        vf = self.vf_extra.get()
        if self.scale.get() != 'same':
            vf = f"scale={self.scale.get().replace('x',':')},{vf}"
        cmd = ['ffmpeg','-y','-hwaccel',self.hwaccel.get(),'-hwaccel_device',self.device.get(),'-i',str(src),'-vf',vf,'-c:v',self.video_codec.get(),'-qp',str(self.qp.get())]
        if self.audio_codec.get() == 'copy': cmd += ['-c:a','copy']
        else: cmd += ['-c:a',self.audio_codec.get()]
        if self.extra_args.get(): cmd += self.extra_args.get().split()
        cmd.append(str(out))
        return cmd

    def convert(self):
        total = len(self.queue); start_all = time.time()
        for i,src in enumerate(self.queue,1):
            if self.stop_flag: break
            while self.pause_flag: time.sleep(0.5)
            out = src.with_stem(src.stem+'(1)').with_suffix('.'+self.container.get())
            self.log_msg(f"[{i}/{total}] {src.name}")
            subprocess.run(self.build_cmd(src,out))
            self.file_progress['value'] = 100
            self.total_progress['value'] = (i/total)*100
            self.time_lbl.config(text=f"Elapsed: {int(time.time()-start_all)}s")
        messagebox.showinfo("Done","Queue finished")

    # ===== DELETE TOOLS =====
    def delete_by_name(self):
        for root,_,files in os.walk(self.source_dir.get()):
            for f in files:
                if self.delete_name.get() in f:
                    os.remove(Path(root)/f)

    def delete_not_by_name(self):
        for root,_,files in os.walk(self.source_dir.get()):
            for f in files:
                if self.delete_not_name.get() and self.delete_not_name.get() not in f:
                    os.remove(Path(root)/f)

    def delete_by_ext(self):
        ext = self.delete_ext.get(); ext = ext if ext.startswith('.') else '.'+ext
        for root,_,files in os.walk(self.source_dir.get()):
            for f in files:
                if Path(f).suffix == ext:
                    os.remove(Path(root)/f)

    def delete_bigger_converted(self):
        for root,_,files in os.walk(self.source_dir.get()):
            for f in files:
                if '(1)' in f:
                    conv = Path(root)/f
                    orig = conv.with_name(f.replace('(1)',''))
                    if orig.exists() and conv.stat().st_size > orig.stat().st_size:
                        os.remove(conv)

if __name__ == '__main__':
    HandBrakeProApp().mainloop()
