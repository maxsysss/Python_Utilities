#!/usr/bin/env python3
"""
Video Converter com Aceleração GPU - HandBrake Style
Suporte: VAAPI (Intel), NVENC (NVIDIA), AMF (AMD), QSV (Intel Quick Sync)
"""

import os
import sys
import subprocess
import threading
import time
import json
import queue
import platform
import re
from datetime import datetime
from pathlib import Path
from collections import defaultdict

# Tenta importar as dependências
try:
    import tkinter as tk
    from tkinter import ttk, filedialog, messagebox, font
    from tkinter.scrolledtext import ScrolledText
except ImportError:
    print("Tkinter não encontrado. Instale com:")
    print("sudo apt-get install python3-tk")
    sys.exit(1)

# Cores inspiradas no HandBrake com foco em GPU
COLORS = {
    'bg_dark': '#1a1a2e',
    'bg_medium': '#16213e',
    'bg_light': '#0f3460',
    'text': '#e6e6e6',
    'accent': '#00b4d8',  # Azul para indicar GPU/tecnologia
    'accent_hover': '#0077b6',
    'nvidia_green': '#76b900',
    'intel_blue': '#0071c5',
    'amd_red': '#ed1c24',
    'success': '#2ecc71',
    'warning': '#f39c12',
    'error': '#e74c3c',
    'panel_bg': '#1c2833',
    'button_bg': '#2c3e50',
    'button_hover': '#34495e',
}

class GPUDetection:
    """Classe para detecção automática de hardware GPU"""
    
    @staticmethod
    def detect_gpu():
        """Detecta qual GPU está disponível no sistema"""
        gpu_info = {
            'available': False,
            'type': None,
            'name': None,
            'encoder': None,
            'vaapi_device': None
        }
        
        try:
            # Verificar se estamos no Linux
            if platform.system() == "Linux":
                # Verificar Intel VAAPI
                if os.path.exists("/dev/dri/renderD128"):
                    gpu_info['available'] = True
                    gpu_info['type'] = 'intel_vaapi'
                    gpu_info['vaapi_device'] = "/dev/dri/renderD128"
                    
                    # Tentar identificar o modelo
                    try:
                        result = subprocess.run(
                            ['lspci', '-nn'],
                            capture_output=True,
                            text=True,
                            check=True
                        )
                        lines = result.stdout.split('\n')
                        for line in lines:
                            if 'VGA compatible controller' in line or 'Display controller' in line:
                                if 'Intel' in line:
                                    gpu_info['name'] = f"Intel {line.split('Intel Corporation ')[1].split('[')[0].strip()}"
                                    break
                    except:
                        gpu_info['name'] = "Intel GPU"
                
                # Verificar NVIDIA
                try:
                    result = subprocess.run(
                        ['nvidia-smi', '--query-gpu=name', '--format=csv,noheader'],
                        capture_output=True,
                        text=True,
                        check=False
                    )
                    if result.returncode == 0 and result.stdout.strip():
                        gpu_info['available'] = True
                        gpu_info['type'] = 'nvidia_nvenc'
                        gpu_info['name'] = result.stdout.strip()
                except:
                    pass
                
                # Verificar AMD
                try:
                    if os.path.exists("/dev/dri/renderD129"):
                        gpu_info['available'] = True
                        gpu_info['type'] = 'amd_amf'
                        gpu_info['name'] = "AMD GPU"
                except:
                    pass
            
            elif platform.system() == "Windows":
                # Verificar NVIDIA no Windows
                try:
                    result = subprocess.run(
                        ['nvidia-smi', '--query-gpu=name', '--format=csv,noheader'],
                        capture_output=True,
                        text=True,
                        shell=True,
                        check=False
                    )
                    if result.returncode == 0 and result.stdout.strip():
                        gpu_info['available'] = True
                        gpu_info['type'] = 'nvidia_nvenc'
                        gpu_info['name'] = result.stdout.strip()
                    else:
                        # Verificar Intel Quick Sync no Windows
                        try:
                            import wmi
                            c = wmi.WMI()
                            for gpu in c.Win32_VideoController():
                                if 'Intel' in gpu.Name:
                                    gpu_info['available'] = True
                                    gpu_info['type'] = 'intel_qsv'
                                    gpu_info['name'] = gpu.Name
                                    break
                        except:
                            pass
                except:
                    pass
            
            elif platform.system() == "Darwin":  # macOS
                # Apple Silicon ou Intel
                try:
                    result = subprocess.run(
                        ['system_profiler', 'SPDisplaysDataType'],
                        capture_output=True,
                        text=True,
                        check=True
                    )
                    if 'Apple M1' in result.stdout or 'Apple M2' in result.stdout:
                        gpu_info['available'] = True
                        gpu_info['type'] = 'apple_videotoolbox'
                        gpu_info['name'] = "Apple Silicon GPU"
                    elif 'Intel' in result.stdout:
                        gpu_info['available'] = True
                        gpu_info['type'] = 'intel_vaapi'
                        gpu_info['name'] = "Intel GPU (macOS)"
                except:
                    pass
            
        except Exception as e:
            print(f"Erro na detecção de GPU: {e}")
        
        # Definir encoder padrão baseado no tipo de GPU
        if gpu_info['type']:
            encoders = {
                'intel_vaapi': 'hevc_vaapi',
                'intel_qsv': 'hevc_qsv',
                'nvidia_nvenc': 'hevc_nvenc',
                'amd_amf': 'hevc_amf',
                'apple_videotoolbox': 'hevc_videotoolbox'
            }
            gpu_info['encoder'] = encoders.get(gpu_info['type'], 'libx265')
        
        return gpu_info
    
    @staticmethod
    def get_ffmpeg_hwaccel_options(gpu_type):
        """Retorna opções de aceleração por hardware para FFmpeg"""
        options = {
            'intel_vaapi': '-hwaccel vaapi -hwaccel_device /dev/dri/renderD128 -hwaccel_output_format vaapi',
            'intel_qsv': '-hwaccel qsv -hwaccel_device /dev/dri/renderD128 -hwaccel_output_format qsv',
            'nvidia_nvenc': '-hwaccel cuda -hwaccel_output_format cuda',
            'amd_amf': '-hwaccel amf',
            'apple_videotoolbox': '-hwaccel videotoolbox'
        }
        return options.get(gpu_type, '')
    
    @staticmethod
    def get_supported_encoders(gpu_type):
        """Retorna codecs suportados por tipo de GPU"""
        encoders = {
            'intel_vaapi': [
                ('HEVC VAAPI', 'hevc_vaapi'),
                ('H.264 VAAPI', 'h264_vaapi'),
                ('VP9 VAAPI', 'vp9_vaapi'),
                ('AV1 VAAPI', 'av1_vaapi')
            ],
            'intel_qsv': [
                ('HEVC QSV', 'hevc_qsv'),
                ('H.264 QSV', 'h264_qsv'),
                ('VP9 QSV', 'vp9_qsv'),
                ('AV1 QSV', 'av1_qsv')
            ],
            'nvidia_nvenc': [
                ('HEVC NVENC', 'hevc_nvenc'),
                ('H.264 NVENC', 'h264_nvenc'),
                ('AV1 NVENC', 'av1_nvenc')
            ],
            'amd_amf': [
                ('HEVC AMF', 'hevc_amf'),
                ('H.264 AMF', 'h264_amf'),
                ('AV1 AMF', 'av1_amf')
            ],
            'apple_videotoolbox': [
                ('HEVC VideoToolbox', 'hevc_videotoolbox'),
                ('H.264 VideoToolbox', 'h264_videotoolbox'),
                ('ProRes VideoToolbox', 'prores_videotoolbox')
            ],
            'software': [
                ('HEVC Software (libx265)', 'libx265'),
                ('H.264 Software (libx264)', 'libx264'),
                ('AV1 Software (libaom-av1)', 'libaom-av1'),
                ('VP9 Software (libvpx-vp9)', 'libvpx-vp9')
            ]
        }
        return encoders.get(gpu_type, []) + encoders['software']

class HandBrakeStyle:
    """Aplicar estilo semelhante ao HandBrake com tema GPU"""
    
    @staticmethod
    def configure_styles():
        style = ttk.Style()
        
        # Configurar tema
        style.theme_create('gpu_converter', parent='clam', settings={
            'TFrame': {
                'configure': {'background': COLORS['bg_dark']}
            },
            'TLabel': {
                'configure': {
                    'background': COLORS['bg_dark'],
                    'foreground': COLORS['text'],
                    'font': ('Segoe UI', 10)
                }
            },
            'TButton': {
                'configure': {
                    'background': COLORS['button_bg'],
                    'foreground': COLORS['text'],
                    'borderwidth': 1,
                    'focuscolor': 'none',
                    'font': ('Segoe UI', 10, 'bold'),
                    'padding': 6
                },
                'map': {
                    'background': [('active', COLORS['button_hover'])],
                    'foreground': [('active', COLORS['text'])]
                }
            },
            'TCheckbutton': {
                'configure': {
                    'background': COLORS['bg_dark'],
                    'foreground': COLORS['text']
                }
            },
            'TRadiobutton': {
                'configure': {
                    'background': COLORS['bg_dark'],
                    'foreground': COLORS['text']
                }
            },
            'TEntry': {
                'configure': {
                    'fieldbackground': COLORS['bg_light'],
                    'foreground': COLORS['text'],
                    'insertcolor': COLORS['text']
                }
            },
            'TCombobox': {
                'configure': {
                    'fieldbackground': COLORS['bg_light'],
                    'foreground': COLORS['text'],
                    'background': COLORS['bg_light']
                }
            },
            'TNotebook': {
                'configure': {
                    'background': COLORS['bg_dark'],
                    'tabmargins': [2, 5, 2, 0]
                }
            },
            'TNotebook.Tab': {
                'configure': {
                    'background': COLORS['bg_medium'],
                    'foreground': COLORS['text'],
                    'padding': [10, 2],
                    'font': ('Segoe UI', 10, 'bold')
                },
                'map': {
                    'background': [('selected', COLORS['accent'])],
                    'foreground': [('selected', COLORS['text'])]
                }
            },
            'TScale': {
                'configure': {
                    'background': COLORS['bg_dark'],
                    'troughcolor': COLORS['bg_light']
                }
            },
            'Horizontal.TProgressbar': {
                'configure': {
                    'background': COLORS['accent'],
                    'troughcolor': COLORS['bg_light'],
                    'borderwidth': 0,
                    'lightcolor': COLORS['accent'],
                    'darkcolor': COLORS['accent']
                }
            },
            'Treeview': {
                'configure': {
                    'background': COLORS['bg_light'],
                    'foreground': COLORS['text'],
                    'fieldbackground': COLORS['bg_light'],
                    'rowheight': 25
                },
                'map': {
                    'background': [('selected', COLORS['accent'])],
                    'foreground': [('selected', COLORS['text'])]
                }
            },
            'Treeview.Heading': {
                'configure': {
                    'background': COLORS['bg_medium'],
                    'foreground': COLORS['text'],
                    'relief': 'flat',
                    'font': ('Segoe UI', 10, 'bold')
                }
            }
        })
        
        style.theme_use('gpu_converter')
        
        # Botões com cores de fabricante
        style.configure('Nvidia.TButton',
                       background=COLORS['nvidia_green'],
                       foreground=COLORS['text'])
        
        style.configure('Intel.TButton',
                       background=COLORS['intel_blue'],
                       foreground=COLORS['text'])
        
        style.configure('AMD.TButton',
                       background=COLORS['amd_red'],
                       foreground=COLORS['text'])
        
        style.configure('GPU.TButton',
                       background=COLORS['accent'],
                       foreground=COLORS['text'],
                       font=('Segoe UI', 10, 'bold'))
        
        style.configure('Success.TButton',
                       background=COLORS['success'],
                       foreground=COLORS['text'])
        
        style.configure('Warning.TButton',
                       background=COLORS['warning'],
                       foreground=COLORS['text'])
        
        style.configure('Error.TButton',
                       background=COLORS['error'],
                       foreground=COLORS['text'])
        
        return style

class VideoFile:
    """Classe para representar um arquivo de vídeo com metadados"""
    def __init__(self, path, selected=True):
        self.path = Path(path)
        self.selected = tk.BooleanVar(value=selected)
        self.converted = "(1)" in self.path.name
        self.status = "Aguardando"
        self.size = self.get_file_size()
        self.duration = "N/A"
        self.resolution = "N/A"
        self.bitrate = "N/A"
        self.codec = "N/A"
        self.gpu_compatible = False
        
    def get_file_size(self):
        try:
            size_bytes = os.path.getsize(self.path)
            return self.format_size(size_bytes)
        except:
            return "N/A"
    
    @staticmethod
    def format_size(size_bytes):
        for unit in ['B', 'KB', 'MB', 'GB']:
            if size_bytes < 1024.0:
                return f"{size_bytes:.1f} {unit}"
            size_bytes /= 1024.0
        return f"{size_bytes:.1f} TB"
    
    def analyze_video(self):
        """Analisa o vídeo para obter metadados"""
        try:
            cmd = [
                'ffprobe',
                '-v', 'quiet',
                '-print_format', 'json',
                '-show_format',
                '-show_streams',
                str(self.path)
            ]
            
            result = subprocess.run(cmd, capture_output=True, text=True, check=True)
            data = json.loads(result.stdout)
            
            # Extrair informações
            if 'format' in data:
                self.duration = float(data['format'].get('duration', 0))
                self.duration = time.strftime("%H:%M:%S", time.gmtime(self.duration))
                self.bitrate = f"{int(float(data['format'].get('bit_rate', 0)) / 1000)} kb/s"
            
            for stream in data.get('streams', []):
                if stream.get('codec_type') == 'video':
                    self.resolution = f"{stream.get('width', 'N/A')}x{stream.get('height', 'N/A')}"
                    self.codec = stream.get('codec_name', 'N/A')
                    break
            
            self.gpu_compatible = True  # Temporariamente sempre compatível
            
        except Exception as e:
            print(f"Erro ao analisar {self.path}: {e}")
            # Se falhar na análise, assume compatível
            self.gpu_compatible = True

class VideoConverterApp:
    def __init__(self, root):
        self.root = root
        self.root.title("GPU Video Converter - Aceleração por Hardware")
        self.root.geometry("1300x850")
        self.root.configure(bg=COLORS['bg_dark'])
        
        # Detectar GPU
        self.gpu_info = GPUDetection.detect_gpu()
        
        # Aplicar estilo
        self.style = HandBrakeStyle.configure_styles()
        
        # Variáveis principais
        self.source_folder = tk.StringVar()
        self.output_folder = tk.StringVar()
        self.use_same_folder = tk.BooleanVar(value=True)
        
        # Configurações de GPU
        self.hardware_accel = tk.BooleanVar(value=self.gpu_info['available'])
        self.gpu_type = tk.StringVar(value=self.gpu_info.get('type', 'software'))
        self.video_encoder = tk.StringVar(value=self.gpu_info.get('encoder', 'libx265'))
        
        # Configurações de qualidade
        self.preset_var = tk.StringVar(value="GPU Fast 1080p")
        self.video_preset = tk.StringVar(value="p4" if 'nvenc' in self.video_encoder.get() else "medium")
        self.video_quality = tk.IntVar(value=23)
        self.video_bitrate = tk.StringVar(value="0")  # 0 = CRF mode
        self.quality_mode = tk.StringVar(value="crf")  # crf or bitrate
        
        # Filtros GPU
        self.gpu_filters = tk.BooleanVar(value=True)
        self.scale_filter = tk.StringVar(value="npp")  # npp for NVIDIA, vaapi for Intel
        
        # Interface
        self.progress_queue = queue.Queue()
        self.converting = False
        self.current_file_index = 0
        self.total_files = 0
        self.start_time = None
        self.video_files = []
        
        self.create_widgets()
        self.load_settings()
        
        # Iniciar atualização de progresso
        self.update_progress()
        
        # Mostrar informação da GPU
        self.show_gpu_info()
    
    def create_widgets(self):
        # Criar layout principal
        self.create_top_bar()
        self.create_main_panels()
        self.create_bottom_bar()
    
    def create_top_bar(self):
        """Barra superior com controles principais e info GPU"""
        top_frame = ttk.Frame(self.root)
        top_frame.pack(fill=tk.X, padx=10, pady=10)
        
        # Título com ícone GPU
        title_frame = ttk.Frame(top_frame)
        title_frame.pack(side=tk.LEFT, fill=tk.Y)
        
        title_label = tk.Label(title_frame, 
                              text="⚡ GPU VIDEO CONVERTER",
                              font=('Segoe UI', 20, 'bold'),
                              bg=COLORS['bg_dark'],
                              fg=COLORS['accent'])
        title_label.pack(side=tk.LEFT, padx=(0, 20))
        
        # Info GPU
        gpu_frame = ttk.Frame(title_frame)
        gpu_frame.pack(side=tk.LEFT, fill=tk.Y)
        
        gpu_color = COLORS.get(f"{self.gpu_info.get('type', '').split('_')[0]}_blue", COLORS['accent'])
        gpu_text = self.gpu_info.get('name', 'CPU') if self.gpu_info['available'] else 'CPU'
        
        self.gpu_status = tk.Label(gpu_frame,
                                  text=f"🔧 {gpu_text}",
                                  font=('Segoe UI', 10, 'bold'),
                                  bg=gpu_color,
                                  fg=COLORS['text'],
                                  padx=10,
                                  pady=5,
                                  relief=tk.RIDGE)
        self.gpu_status.pack()
        
        # Botões de ação
        action_frame = ttk.Frame(top_frame)
        action_frame.pack(side=tk.RIGHT)
        
        ttk.Button(action_frame, text="📂 Abrir",
                  command=self.browse_source,
                  style='GPU.TButton').pack(side=tk.LEFT, padx=2)
        ttk.Button(action_frame, text="⚡ Iniciar",
                  command=self.start_conversion,
                  style='Success.TButton').pack(side=tk.LEFT, padx=2)
        ttk.Button(action_frame, text="⏹️ Parar",
                  command=self.stop_conversion,
                  style='Error.TButton').pack(side=tk.LEFT, padx=2)
    
    def create_main_panels(self):
        """Painéis principais (esquerda e direita)"""
        main_frame = ttk.PanedWindow(self.root, orient=tk.HORIZONTAL)
        main_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=(0, 10))
        
        # Painel esquerdo - Fila de arquivos (60%)
        left_panel = ttk.Frame(main_frame)
        main_frame.add(left_panel, weight=6)
        self.create_queue_panel(left_panel)
        
        # Painel direito - Configurações (40%)
        right_panel = ttk.Frame(main_frame)
        main_frame.add(right_panel, weight=4)
        self.create_settings_panel(right_panel)
    
    def create_queue_panel(self, parent):
        """Painel da fila de arquivos"""
        # Frame de título
        title_frame = ttk.Frame(parent)
        title_frame.pack(fill=tk.X, pady=(0, 5))
        
        tk.Label(title_frame, text="FILA DE CONVERSÃO GPU",
                font=('Segoe UI', 12, 'bold'),
                bg=COLORS['bg_dark'],
                fg=COLORS['accent']).pack(side=tk.LEFT)
        
        # Controles da fila
        queue_controls = ttk.Frame(title_frame)
        queue_controls.pack(side=tk.RIGHT)
        
        ttk.Button(queue_controls, text="Adicionar Arquivo",
                  command=self.add_single_file).pack(side=tk.LEFT, padx=2)
        ttk.Button(queue_controls, text="Adicionar Pasta",
                  command=self.browse_folder).pack(side=tk.LEFT, padx=2)
        ttk.Button(queue_controls, text="Analisar",
                  command=self.analyze_videos).pack(side=tk.LEFT, padx=2)
        
        # Treeview para arquivos
        tree_frame = ttk.Frame(parent)
        tree_frame.pack(fill=tk.BOTH, expand=True)
        
        # Criar Treeview
        columns = ('select', 'status', 'file', 'resolution', 'codec', 'size', 'gpu')
        self.tree = ttk.Treeview(tree_frame, columns=columns, show='tree headings', height=15)
        
        # Configurar colunas
        self.tree.heading('select', text='✓')
        self.tree.heading('status', text='Status')
        self.tree.heading('file', text='Arquivo')
        self.tree.heading('resolution', text='Resolução')
        self.tree.heading('codec', text='Codec')
        self.tree.heading('size', text='Tamanho')
        self.tree.heading('gpu', text='GPU OK')
        
        self.tree.column('select', width=30, anchor='center')
        self.tree.column('status', width=100, anchor='center')
        self.tree.column('file', width=200, anchor='w')
        self.tree.column('resolution', width=100, anchor='center')
        self.tree.column('codec', width=80, anchor='center')
        self.tree.column('size', width=80, anchor='center')
        self.tree.column('gpu', width=60, anchor='center')
        
        # Scrollbars
        vsb = ttk.Scrollbar(tree_frame, orient="vertical", command=self.tree.yview)
        hsb = ttk.Scrollbar(tree_frame, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        
        # Layout
        self.tree.grid(row=0, column=0, sticky='nsew')
        vsb.grid(row=0, column=1, sticky='ns')
        hsb.grid(row=1, column=0, sticky='ew')
        
        tree_frame.grid_rowconfigure(0, weight=1)
        tree_frame.grid_columnconfigure(0, weight=1)
        
        # Controles inferiores
        queue_bottom = ttk.Frame(parent)
        queue_bottom.pack(fill=tk.X, pady=(5, 0))
        
        ttk.Button(queue_bottom, text="Selecionar Todos",
                  command=self.select_all_videos).pack(side=tk.LEFT, padx=2)
        ttk.Button(queue_bottom, text="Deselecionar Todos",
                  command=self.deselect_all_videos).pack(side=tk.LEFT, padx=2)
        ttk.Button(queue_bottom, text="Remover Selecionados",
                  command=self.remove_selected).pack(side=tk.LEFT, padx=2)
        ttk.Button(queue_bottom, text="Limpar Fila",
                  command=self.clear_queue).pack(side=tk.LEFT, padx=2)
        
        # Informações da fila
        info_frame = ttk.Frame(parent)
        info_frame.pack(fill=tk.X, pady=(5, 0))
        
        self.queue_info = tk.Label(info_frame, text="Fila vazia",
                                  bg=COLORS['bg_dark'],
                                  fg=COLORS['text'],
                                  font=('Segoe UI', 9))
        self.queue_info.pack(side=tk.LEFT)
        
        self.gpu_info_label = tk.Label(info_frame, text="",
                                      bg=COLORS['bg_dark'],
                                      fg=COLORS['accent'],
                                      font=('Segoe UI', 9))
        self.gpu_info_label.pack(side=tk.RIGHT)
    
    def create_settings_panel(self, parent):
        """Painel de configurações com foco em GPU"""
        notebook = ttk.Notebook(parent)
        notebook.pack(fill=tk.BOTH, expand=True)
        
        # Aba: Presets GPU
        presets_frame = ttk.Frame(notebook)
        notebook.add(presets_frame, text="⚡ Presets GPU")
        self.create_gpu_presets_tab(presets_frame)
        
        # Aba: Codec GPU
        codec_frame = ttk.Frame(notebook)
        notebook.add(codec_frame, text="🎬 Codec GPU")
        self.create_gpu_codec_tab(codec_frame)
        
        # Aba: Qualidade
        quality_frame = ttk.Frame(notebook)
        notebook.add(quality_frame, text="📊 Qualidade")
        self.create_quality_tab(quality_frame)
        
        # Aba: Filtros GPU
        filters_frame = ttk.Frame(notebook)
        notebook.add(filters_frame, text="🔧 Filtros GPU")
        self.create_gpu_filters_tab(filters_frame)
        
        # Aba: Avançado GPU
        advanced_frame = ttk.Frame(notebook)
        notebook.add(advanced_frame, text="⚙️ Avançado GPU")
        self.create_gpu_advanced_tab(advanced_frame)
    
    def create_gpu_presets_tab(self, parent):
        """Aba de presets otimizados para GPU"""
        frame = ttk.Frame(parent)
        frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        # Lista de presets GPU
        gpu_presets = [
            "⚡ GPU Ultra Fast",
            "⚡ GPU Fast 1080p",
            "⚡ GPU HQ 1080p",
            "⚡ GPU 4K Fast",
            "⚡ GPU 4K HQ",
            "🎥 GPU Filme",
            "📱 GPU Mobile",
            "🌐 GPU Web",
            "💾 GPU Archive"
        ]
        
        # Radio buttons para presets
        self.preset_var = tk.StringVar(value=gpu_presets[0])
        
        for i, preset in enumerate(gpu_presets):
            rb = ttk.Radiobutton(frame, text=preset, variable=self.preset_var, 
                                value=preset, style='TRadiobutton')
            rb.pack(anchor=tk.W, pady=3)
        
        # Botão aplicar preset
        ttk.Button(frame, text="Aplicar Preset GPU",
                  command=self.apply_gpu_preset,
                  style='GPU.TButton').pack(pady=10)
        
        # Info do preset atual
        preset_info = tk.Label(frame, text="",
                              bg=COLORS['bg_dark'],
                              fg=COLORS['text'],
                              font=('Segoe UI', 9),
                              wraplength=300,
                              justify=tk.LEFT)
        preset_info.pack(pady=5)
        
        # Atualizar info baseado no preset
        def update_preset_info(*args):
            preset = self.preset_var.get()
            info = {
                "⚡ GPU Ultra Fast": "Máxima velocidade, qualidade reduzida",
                "⚡ GPU Fast 1080p": "Bom equilíbrio velocidade/qualidade",
                "⚡ GPU HQ 1080p": "Alta qualidade, velocidade moderada",
                "⚡ GPU 4K Fast": "Otimizado para 4K, velocidade priorizada",
                "⚡ GPU 4K HQ": "Alta qualidade 4K",
                "🎥 GPU Filme": "Perfil filme, cores ricas",
                "📱 GPU Mobile": "Otimizado para dispositivos móveis",
                "🌐 GPU Web": "Para streaming web",
                "💾 GPU Archive": "Máxima compactação"
            }
            preset_info.config(text=info.get(preset, ""))
        
        self.preset_var.trace('w', update_preset_info)
        update_preset_info()
    
    def create_gpu_codec_tab(self, parent):
        """Aba de seleção de codec GPU"""
        frame = ttk.Frame(parent)
        frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        # Detecção de GPU
        gpu_frame = ttk.LabelFrame(frame, text="Detecção de Hardware", padding=10)
        gpu_frame.pack(fill=tk.X, pady=(0, 15))
        
        gpu_text = f"{self.gpu_info.get('name', 'CPU')}"
        if self.gpu_info['available']:
            gpu_text += f" ({self.gpu_info.get('type', '').upper()})"
        
        tk.Label(gpu_frame, text=gpu_text,
                bg=COLORS['bg_dark'],
                fg=COLORS['accent'],
                font=('Segoe UI', 11, 'bold')).pack()
        
        # Codecs disponíveis
        codec_frame = ttk.LabelFrame(frame, text="Codecs GPU Disponíveis", padding=10)
        codec_frame.pack(fill=tk.BOTH, expand=True)
        
        # Lista de codecs baseado na GPU detectada
        encoders = GPUDetection.get_supported_encoders(self.gpu_type.get())
        
        # Frame com scroll para codecs
        codec_scroll = ttk.Frame(codec_frame)
        codec_scroll.pack(fill=tk.BOTH, expand=True)
        
        canvas = tk.Canvas(codec_scroll, bg=COLORS['bg_dark'], highlightthickness=0)
        scrollbar = ttk.Scrollbar(codec_scroll, orient="vertical", command=canvas.yview)
        scrollable_frame = ttk.Frame(canvas)
        
        scrollable_frame.bind(
            "<Configure>",
            lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
        )
        
        canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)
        
        # Adicionar codecs como radio buttons
        self.video_encoder = tk.StringVar(value=encoders[0][1] if encoders else 'libx265')
        
        for display_name, codec_name in encoders:
            # Colorir baseado no fabricante
            color = COLORS['text']
            if 'nvenc' in codec_name:
                color = COLORS['nvidia_green']
            elif 'vaapi' in codec_name or 'qsv' in codec_name:
                color = COLORS['intel_blue']
            elif 'amf' in codec_name:
                color = COLORS['amd_red']
            elif 'videotoolbox' in codec_name:
                color = COLORS['accent']
            
            rb = tk.Radiobutton(scrollable_frame, text=display_name,
                               variable=self.video_encoder, value=codec_name,
                               bg=COLORS['bg_dark'], fg=color,
                               selectcolor=COLORS['bg_medium'],
                               activebackground=COLORS['bg_dark'],
                               activeforeground=color,
                               font=('Segoe UI', 10))
            rb.pack(anchor=tk.W, pady=2)
        
        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
    
    def create_quality_tab(self, parent):
        """Aba de configurações de qualidade"""
        frame = ttk.Frame(parent)
        frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        # Modo de qualidade
        mode_frame = ttk.Frame(frame)
        mode_frame.pack(fill=tk.X, pady=(0, 15))
        
        ttk.Label(mode_frame, text="Modo de Qualidade:").pack(side=tk.LEFT)
        
        quality_modes = ttk.Combobox(mode_frame, textvariable=self.quality_mode,
                                    values=["crf", "bitrate"], state="readonly", width=10)
        quality_modes.pack(side=tk.LEFT, padx=5)
        
        # CRF/Quality Slider
        self.crf_frame = ttk.LabelFrame(frame, text="Controle de Qualidade (CRF)", padding=10)
        self.crf_frame.pack(fill=tk.X, pady=(0, 10))
        
        ttk.Label(self.crf_frame, text="Qualidade (CRF):").pack(anchor=tk.W)
        
        crf_scale = ttk.Scale(self.crf_frame, from_=0, to=51, variable=self.video_quality,
                             orient=tk.HORIZONTAL, length=250)
        crf_scale.pack(fill=tk.X, pady=5)
        
        crf_value = ttk.Frame(self.crf_frame)
        crf_value.pack(fill=tk.X)
        
        self.crf_label = tk.Label(crf_value, text=str(self.video_quality.get()),
                                 bg=COLORS['bg_dark'], fg=COLORS['accent'],
                                 font=('Segoe UI', 11, 'bold'))
        self.crf_label.pack()
        
        # Labels de referência
        ref_frame = ttk.Frame(self.crf_frame)
        ref_frame.pack(fill=tk.X)
        
        tk.Label(ref_frame, text="0 = Lossless", bg=COLORS['bg_dark'], fg=COLORS['text']).pack(side=tk.LEFT)
        tk.Label(ref_frame, text="18 = Visually Lossless", bg=COLORS['bg_dark'], fg=COLORS['text']).pack(side=tk.LEFT, padx=20)
        tk.Label(ref_frame, text="23 = Default", bg=COLORS['bg_dark'], fg=COLORS['text']).pack(side=tk.LEFT)
        tk.Label(ref_frame, text="51 = Worst", bg=COLORS['bg_dark'], fg=COLORS['text']).pack(side=tk.RIGHT)
        
        # Bitrate Control (inicialmente oculto)
        self.bitrate_frame = ttk.LabelFrame(frame, text="Controle de Bitrate", padding=10)
        
        ttk.Label(self.bitrate_frame, text="Bitrate (kbps):").pack(anchor=tk.W)
        
        bitrate_scale = ttk.Scale(self.bitrate_frame, from_=500, to=20000,
                                 orient=tk.HORIZONTAL, length=250)
        bitrate_scale.pack(fill=tk.X, pady=5)
        
        # Preset/Speed
        preset_frame = ttk.LabelFrame(frame, text="Velocidade/Preset GPU", padding=10)
        preset_frame.pack(fill=tk.X, pady=(10, 0))
        
        presets = []
        if 'nvenc' in self.video_encoder.get():
            presets = ["p1", "p2", "p3", "p4", "p5", "p6", "p7"]
        elif 'vaapi' in self.video_encoder.get() or 'qsv' in self.video_encoder.get():
            presets = ["veryslow", "slower", "slow", "medium", "fast", "faster", "veryfast"]
        else:
            presets = ["ultrafast", "superfast", "veryfast", "faster", "fast", "medium", "slow", "slower", "veryslow"]
        
        preset_combo = ttk.Combobox(preset_frame, textvariable=self.video_preset,
                                   values=presets, state="readonly", width=15)
        preset_combo.pack()
        
        # Atualizar interface baseado no modo
        def update_quality_mode(*args):
            if self.quality_mode.get() == "crf":
                self.crf_frame.pack(fill=tk.X, pady=(0, 10))
                self.bitrate_frame.pack_forget()
            else:
                self.crf_frame.pack_forget()
                self.bitrate_frame.pack(fill=tk.X, pady=(0, 10))
        
        self.quality_mode.trace('w', update_quality_mode)
        self.video_quality.trace('w', lambda *args: self.crf_label.config(text=str(self.video_quality.get())))
        
        update_quality_mode()
    
    def create_gpu_filters_tab(self, parent):
        """Aba de filtros otimizados para GPU"""
        frame = ttk.Frame(parent)
        frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        # Habilitar filtros GPU
        ttk.Checkbutton(frame, text="Usar filtros GPU (mais rápido)",
                       variable=self.gpu_filters).pack(anchor=tk.W, pady=(0, 15))
        
        # Escala GPU
        scale_frame = ttk.Frame(frame)
        scale_frame.pack(fill=tk.X, pady=(0, 10))
        
        ttk.Label(scale_frame, text="Escala GPU:").pack(side=tk.LEFT)
        
        scale_methods = []
        if 'nvenc' in self.video_encoder.get():
            scale_methods = ["npp", "cuda"]
        elif 'vaapi' in self.video_encoder.get():
            scale_methods = ["vaapi"]
        elif 'qsv' in self.video_encoder.get():
            scale_methods = ["qsv"]
        else:
            scale_methods = ["bicubic", "lanczos", "bilinear"]
        
        scale_combo = ttk.Combobox(scale_frame, textvariable=self.scale_filter,
                                  values=scale_methods, state="readonly", width=15)
        scale_combo.pack(side=tk.LEFT, padx=5)
        
        # Desentrelaçamento GPU
        deint_frame = ttk.Frame(frame)
        deint_frame.pack(fill=tk.X, pady=(0, 10))
        
        self.deinterlace = tk.BooleanVar(value=False)
        self.deint_method = tk.StringVar(value="yadif")
        
        ttk.Checkbutton(deint_frame, text="Desentrelaçar GPU:",
                       variable=self.deinterlace).pack(side=tk.LEFT)
        
        deint_combo = ttk.Combobox(deint_frame, textvariable=self.deint_method,
                                  values=["yadif", "bwdif", "nnedi"], state="readonly", width=10)
        deint_combo.pack(side=tk.LEFT, padx=5)
        
        # Denoise GPU
        denoise_frame = ttk.Frame(frame)
        denoise_frame.pack(fill=tk.X, pady=(0, 10))
        
        self.denoise = tk.BooleanVar(value=False)
        self.denoise_strength = tk.IntVar(value=5)
        
        ttk.Checkbutton(denoise_frame, text="Redução de Ruído GPU:",
                       variable=self.denoise).pack(side=tk.LEFT)
        
        denoise_scale = ttk.Scale(denoise_frame, from_=1, to=10,
                                 variable=self.denoise_strength,
                                 orient=tk.HORIZONTAL, length=150)
        denoise_scale.pack(side=tk.LEFT, padx=5)
        
        # Resolução de saída
        res_frame = ttk.LabelFrame(frame, text="Resolução de Saída", padding=10)
        res_frame.pack(fill=tk.X, pady=(10, 0))
        
        res_grid = ttk.Frame(res_frame)
        res_grid.pack()
        
        resolutions = [
            ("Original", "original"),
            ("480p", "854x480"),
            ("720p", "1280x720"),
            ("1080p", "1920x1080"),
            ("1440p", "2560x1440"),
            ("4K", "3840x2160"),
            ("Personalizado", "custom")
        ]
        
        self.resolution_var = tk.StringVar(value="original")
        
        for i, (name, res) in enumerate(resolutions):
            rb = ttk.Radiobutton(res_grid, text=name, variable=self.resolution_var,
                                value=res, style='TRadiobutton')
            rb.grid(row=i//4, column=i%4, padx=5, pady=2, sticky=tk.W)
    
    def create_gpu_advanced_tab(self, parent):
        """Aba de configurações avançadas de GPU"""
        frame = ttk.Frame(parent)
        frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        # Opções avançadas de GPU
        advanced_frame = ttk.LabelFrame(frame, text="Opções Avançadas GPU", padding=10)
        advanced_frame.pack(fill=tk.X, pady=(0, 10))
        
        # B-Frames
        bframe_frame = ttk.Frame(advanced_frame)
        bframe_frame.pack(fill=tk.X, pady=(0, 5))
        
        ttk.Label(bframe_frame, text="B-Frames:").pack(side=tk.LEFT)
        self.bframes = tk.StringVar(value="auto")
        bframe_combo = ttk.Combobox(bframe_frame, textvariable=self.bframes,
                                   values=["auto", "0", "1", "2", "3", "4", "5"],
                                   state="readonly", width=10)
        bframe_combo.pack(side=tk.LEFT, padx=5)
        
        # Lookahead
        lookahead_frame = ttk.Frame(advanced_frame)
        lookahead_frame.pack(fill=tk.X, pady=(0, 5))
        
        ttk.Label(lookahead_frame, text="Lookahead:").pack(side=tk.LEFT)
        self.lookahead = tk.StringVar(value="auto")
        lookahead_combo = ttk.Combobox(lookahead_frame, textvariable=self.lookahead,
                                      values=["auto", "0", "5", "10", "15", "20", "25"],
                                      state="readonly", width=10)
        lookahead_combo.pack(side=tk.LEFT, padx=5)
        
        # Two-Pass
        self.two_pass = tk.BooleanVar(value=False)
        ttk.Checkbutton(advanced_frame, text="Two-Pass Encoding (melhor qualidade)",
                       variable=self.two_pass).pack(anchor=tk.W, pady=5)
        
        # Comandos FFmpeg personalizados
        cmd_frame = ttk.LabelFrame(frame, text="Comandos FFmpeg GPU", padding=10)
        cmd_frame.pack(fill=tk.BOTH, expand=True)
        
        self.ffmpeg_cmd = ScrolledText(cmd_frame, height=8,
                                      bg=COLORS['bg_light'],
                                      fg=COLORS['text'],
                                      insertbackground=COLORS['text'],
                                      font=('Consolas', 9))
        self.ffmpeg_cmd.pack(fill=tk.BOTH, expand=True)
        
        # Inserir comando baseado na GPU
        gpu_cmd = GPUDetection.get_ffmpeg_hwaccel_options(self.gpu_type.get())
        self.ffmpeg_cmd.insert('1.0', gpu_cmd)
        
        # Botões para comandos pré-definidos
        cmd_buttons = ttk.Frame(cmd_frame)
        cmd_buttons.pack(fill=tk.X, pady=(5, 0))
        
        predef_commands = [
            ("Intel VAAPI", "-hwaccel vaapi -hwaccel_device /dev/dri/renderD128 -vf 'format=nv12,hwupload'"),
            ("NVIDIA NVENC", "-hwaccel cuda -hwaccel_output_format cuda"),
            ("Intel QSV", "-hwaccel qsv -hwaccel_device /dev/dri/renderD128"),
            ("AMD AMF", "-hwaccel amf"),
            ("Apple VT", "-hwaccel videotoolbox")
        ]
        
        for name, cmd in predef_commands:
            ttk.Button(cmd_buttons, text=name,
                      command=lambda c=cmd: self.insert_ffmpeg_cmd(c)).pack(side=tk.LEFT, padx=2)
    
    def create_bottom_bar(self):
        """Barra inferior com progresso e informações de GPU"""
        bottom_frame = ttk.Frame(self.root)
        bottom_frame.pack(fill=tk.X, padx=10, pady=(0, 10))
        
        # Informações de arquivo atual
        current_frame = ttk.Frame(bottom_frame)
        current_frame.pack(fill=tk.X, pady=(0, 5))
        
        self.current_file = tk.Label(current_frame, text="Pronto para converter",
                                    bg=COLORS['bg_dark'],
                                    fg=COLORS['text'],
                                    font=('Segoe UI', 9))
        self.current_file.pack(anchor=tk.W)
        
        # Barra de progresso principal
        progress_frame = ttk.Frame(bottom_frame)
        progress_frame.pack(fill=tk.X, pady=(0, 5))
        
        self.main_progress = ttk.Progressbar(progress_frame, mode='determinate', length=800)
        self.main_progress.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 10))
        
        self.progress_percent = tk.Label(progress_frame, text="0%",
                                        bg=COLORS['bg_dark'],
                                        fg=COLORS['accent'],
                                        font=('Segoe UI', 10, 'bold'))
        self.progress_percent.pack(side=tk.RIGHT)
        
        # Informações de tempo e velocidade
        info_frame = ttk.Frame(bottom_frame)
        info_frame.pack(fill=tk.X)
        
        self.time_label = tk.Label(info_frame, text="Tempo: 00:00:00",
                                  bg=COLORS['bg_dark'],
                                  fg=COLORS['text'])
        self.time_label.pack(side=tk.LEFT)
        
        self.eta_label = tk.Label(info_frame, text="ETA: --:--:--",
                                 bg=COLORS['bg_dark'],
                                 fg=COLORS['text'])
        self.eta_label.pack(side=tk.LEFT, padx=20)
        
        self.speed_label = tk.Label(info_frame, text="Velocidade: --x",
                                   bg=COLORS['bg_dark'],
                                   fg=COLORS['accent'])
        self.speed_label.pack(side=tk.RIGHT)
    
    # ========== MÉTODOS DE FUNCIONALIDADE GPU ==========
    
    def show_gpu_info(self):
        """Mostra informações da GPU detectada"""
        if self.gpu_info['available']:
            color = COLORS.get(f"{self.gpu_info['type'].split('_')[0]}_blue", COLORS['accent'])
            self.gpu_status.config(bg=color, 
                                  text=f"⚡ {self.gpu_info['name']} ({self.gpu_info['type'].upper()})")
            self.gpu_info_label.config(text=f"GPU: {self.gpu_info['name']} | Codec: {self.gpu_info['encoder']}")
        else:
            self.gpu_status.config(bg=COLORS['warning'], 
                                  text="⚠️ Sem GPU detectada (usando CPU)")
            self.gpu_info_label.config(text="Modo CPU: usando codificação por software")
    
    def browse_source(self):
        """Abrir arquivo ou pasta de origem"""
        choice = messagebox.askquestion("Selecionar Origem",
                                       "Deseja selecionar uma pasta inteira ou arquivos individuais?",
                                       icon='question')
        
        if choice == 'yes':  # Pasta
            folder = filedialog.askdirectory(title="Selecione a pasta com os vídeos")
            if folder:
                self.source_folder.set(folder)
                self.scan_folder(folder)
        else:  # Arquivos
            files = filedialog.askopenfilenames(
                title="Selecione os arquivos de vídeo",
                filetypes=[
                    ("Todos os vídeos", "*.mp4 *.avi *.mkv *.mov *.wmv *.flv *.webm *.m4v *.mpg *.mpeg *.ts *.m2ts *.vob *.ogv"),
                    ("Todos os arquivos", "*.*")
                ]
            )
            if files:
                self.add_files_to_queue(files)
    
    def browse_folder(self):
        """Selecionar pasta para adicionar à fila"""
        folder = filedialog.askdirectory(title="Selecione a pasta com os vídeos")
        if folder:
            self.scan_folder(folder)
    
    def add_single_file(self):
        """Adicionar arquivo único à fila - MÉTODO CORRIGIDO"""
        files = filedialog.askopenfilenames(
            title="Selecione os arquivos de vídeo",
            filetypes=[
                ("Todos os vídeos", "*.mp4 *.avi *.mkv *.mov *.wmv *.flv *.webm *.m4v *.mpg *.mpeg *.ts *.m2ts *.vob *.ogv"),
                ("Todos os arquivos", "*.*")
            ]
        )
        if files:
            self.add_files_to_queue(files)
    
    def scan_folder(self, folder):
        """Escaneia pasta recursivamente por vídeos - MÉTODO CORRIGIDO"""
        print(f"🔍 Escaneando pasta: {folder}")
        
        # Lista extensões de vídeo suportadas
        video_extensions = {
            '.mp4', '.avi', '.mkv', '.mov', '.wmv', '.flv', '.webm', 
            '.m4v', '.mpg', '.mpeg', '.m2v', '.m4v', '.mpv',
            '.3gp', '.3g2', '.f4v', '.f4p', '.f4a', '.f4b',
            '.ts', '.m2ts', '.mts', '.vob', '.ogv', '.ogg',
            '.divx', '.xvid', '.asf', '.rm', '.rmvb', '.dv',
            '.mxf', '.m4a', '.qt', '.yuv', '.dat'
        }
        
        video_files = []
        count = 0
        
        for root, dirs, files in os.walk(folder):
            for file in files:
                file_path = Path(root) / file
                file_extension = file_path.suffix.lower()
                
                # Verificar se é um arquivo de vídeo
                if file_extension in video_extensions:
                    # Verificar se já foi convertido (contém "(1)" no nome)
                    if "(1)" not in file:
                        video_files.append(file_path)
                        count += 1
                        print(f"  ✅ Encontrado: {file_path.name}")
                    else:
                        print(f"  ⚠️  Ignorado (já convertido): {file_path.name}")
                else:
                    # Tentar verificar pelo conteúdo do arquivo se não tiver extensão
                    if file_extension == '' or file_extension not in video_extensions:
                        try:
                            # Verificar se é um vídeo pelo comando file
                            result = subprocess.run(
                                ['file', '--brief', str(file_path)],
                                capture_output=True,
                                text=True,
                                check=False
                            )
                            if 'video' in result.stdout.lower() or 'media' in result.stdout.lower():
                                if "(1)" not in file:
                                    video_files.append(file_path)
                                    count += 1
                                    print(f"  🔍 Detectado como vídeo: {file_path.name}")
                        except:
                            pass
        
        print(f"📊 Total encontrado: {count} vídeos")
        
        if video_files:
            # Adicionar à fila
            self.add_files_to_queue(video_files)
            messagebox.showinfo("Sucesso", f"{len(video_files)} vídeos adicionados à fila.")
        else:
            messagebox.showwarning("Aviso", "Nenhum vídeo encontrado na pasta selecionada.")
    
    def add_files_to_queue(self, files):
        """Adiciona arquivos à fila de conversão - MÉTODO CORRIGIDO"""
        for file_path in files:
            # Verificar se o arquivo já está na fila
            existing_paths = [str(v.path) for v in self.video_files]
            if str(file_path) in existing_paths:
                print(f"  ⚠️  Já na fila: {file_path.name}")
                continue
                
            video_file = VideoFile(file_path)
            
            # Tentar analisar o vídeo, mas não bloquear se falhar
            try:
                video_file.analyze_video()
            except:
                pass
            
            self.video_files.append(video_file)
            
            # Determinar cor do status GPU
            gpu_color = COLORS['success'] if video_file.gpu_compatible else COLORS['warning']
            gpu_text = "✓" if video_file.gpu_compatible else "⚠"
            
            # Adicionar à Treeview - CORREÇÃO AQUI
            item_id = self.tree.insert('', 'end', 
                                     text=video_file.path.name,  # Coluna #0 (display column)
                                     values=(
                                         "✓" if video_file.selected.get() else "○",
                                         video_file.status,
                                         video_file.path.name,
                                         video_file.resolution,
                                         video_file.codec,
                                         video_file.size,
                                         gpu_text
                                     ))
            
            # Armazenar o caminho completo como um dado customizado
            self.tree.set(item_id, '#0', video_file.path.name)  # Isso é opcional, já definimos no text
            
            # Colorir linha baseado na compatibilidade GPU
            if video_file.gpu_compatible:
                self.tree.tag_configure('gpu_ok', foreground=COLORS['success'])
                self.tree.item(item_id, tags=('gpu_ok',))
            else:
                self.tree.tag_configure('gpu_warning', foreground=COLORS['warning'])
                self.tree.item(item_id, tags=('gpu_warning',))
            
            # Armazenar o caminho completo em um atributo customizado do item
            self.tree.item(item_id, tags=(str(file_path),))
        
        self.update_queue_info()
    
    def analyze_videos(self):
        """Analisa todos os vídeos na fila"""
        if not self.video_files:
            messagebox.showwarning("Aviso", "Nenhum vídeo na fila para analisar.")
            return
            
        progress_window = tk.Toplevel(self.root)
        progress_window.title("Analisando Vídeos")
        progress_window.geometry("300x100")
        progress_window.configure(bg=COLORS['bg_dark'])
        
        tk.Label(progress_window, text="Analisando metadados dos vídeos...",
                bg=COLORS['bg_dark'], fg=COLORS['text']).pack(pady=10)
        
        progress_bar = ttk.Progressbar(progress_window, mode='indeterminate')
        progress_bar.pack(pady=10)
        progress_bar.start()
        
        def analyze_thread():
            for i, video_file in enumerate(self.video_files):
                try:
                    video_file.analyze_video()
                except Exception as e:
                    print(f"Erro ao analisar {video_file.path}: {e}")
                
                # Atualizar Treeview
                for item in self.tree.get_children():
                    # Usar o text (nome do arquivo) para encontrar o item correto
                    if self.tree.item(item, 'text') == video_file.path.name:
                        self.tree.set(item, 'resolution', video_file.resolution)
                        self.tree.set(item, 'codec', video_file.codec)
                        self.tree.set(item, 'gpu', "✓" if video_file.gpu_compatible else "⚠")
                        break
            
            progress_window.destroy()
            self.root.after(0, lambda: messagebox.showinfo("Análise", "Análise de vídeos concluída."))
        
        thread = threading.Thread(target=analyze_thread)
        thread.daemon = True
        thread.start()
    
    def update_queue_info(self):
        """Atualiza informações da fila"""
        total = len(self.video_files)
        selected = sum(1 for v in self.video_files if v.selected.get())
        gpu_ok = sum(1 for v in self.video_files if v.gpu_compatible)
        
        self.queue_info.config(text=f"{selected}/{total} selecionados | {gpu_ok} compatíveis com GPU")
    
    def select_all_videos(self):
        """Seleciona todos os vídeos na fila"""
        for video_file in self.video_files:
            video_file.selected.set(True)
        
        # Atualizar Treeview
        for item in self.tree.get_children():
            self.tree.set(item, 'select', '✓')
        
        self.update_queue_info()
    
    def deselect_all_videos(self):
        """Deseleciona todos os vídeos na fila"""
        for video_file in self.video_files:
            video_file.selected.set(False)
        
        # Atualizar Treeview
        for item in self.tree.get_children():
            self.tree.set(item, 'select', '○')
        
        self.update_queue_info()
    
    def remove_selected(self):
        """Remove vídeos selecionados da fila"""
        selected_items = []
        for item in self.tree.get_children():
            if self.tree.item(item, 'values')[0] == '✓':
                selected_items.append(item)
        
        for item in selected_items:
            file_name = self.tree.item(item, 'text')
            self.tree.delete(item)
            # Encontrar e remover o vídeo correspondente
            for i, video_file in enumerate(self.video_files):
                if video_file.path.name == file_name:
                    del self.video_files[i]
                    break
        
        self.update_queue_info()
    
    def clear_queue(self):
        """Limpa a fila de conversão"""
        if not self.video_files:
            return
            
        if messagebox.askyesno("Confirmar", "Limpar toda a fila?"):
            self.tree.delete(*self.tree.get_children())
            self.video_files.clear()
            self.update_queue_info()
            self.current_file.config(text="Fila limpa")
    
    def apply_gpu_preset(self):
        """Aplica o preset GPU selecionado"""
        preset = self.preset_var.get()
        
        # Configurar baseado no preset
        if "Ultra Fast" in preset:
            self.video_quality.set(28)
            self.video_preset.set("p1" if 'nvenc' in self.video_encoder.get() else "ultrafast")
        elif "Fast 1080p" in preset:
            self.video_quality.set(24)
            self.video_preset.set("p3" if 'nvenc' in self.video_encoder.get() else "fast")
        elif "HQ 1080p" in preset:
            self.video_quality.set(20)
            self.video_preset.set("p5" if 'nvenc' in self.video_encoder.get() else "slow")
        elif "4K" in preset:
            self.video_quality.set(22)
            self.video_preset.set("p4" if 'nvenc' in self.video_encoder.get() else "medium")
        
        messagebox.showinfo("Preset Aplicado", f"Preset '{preset}' aplicado com otimizações GPU.")
    
    def insert_ffmpeg_cmd(self, cmd):
        """Insere comando FFmpeg no campo de texto"""
        self.ffmpeg_cmd.insert(tk.END, " " + cmd)
    
    def build_gpu_ffmpeg_command(self, input_path, output_path):
        """Constrói comando FFmpeg otimizado para GPU"""
        cmd_parts = ["ffmpeg"]
        
        # Hardware acceleration
        hw_accel = GPUDetection.get_ffmpeg_hwaccel_options(self.gpu_type.get())
        if hw_accel:
            cmd_parts.extend(hw_accel.split())
        
        # Input
        cmd_parts.extend(["-i", str(input_path)])
        
        # Filtros GPU
        filters = []
        
        # Escala GPU
        if self.resolution_var.get() != "original" and self.resolution_var.get() != "custom":
            width, height = self.resolution_var.get().split('x')
            if self.gpu_filters.get():
                if 'nvenc' in self.video_encoder.get():
                    filters.append(f"scale_npp={width}:{height}")
                elif 'vaapi' in self.video_encoder.get():
                    filters.append(f"scale_vaapi={width}:{height}")
                elif 'qsv' in self.video_encoder.get():
                    filters.append(f"scale_qsv={width}:{height}")
                else:
                    filters.append(f"scale={width}:{height}")
            else:
                filters.append(f"scale={width}:{height}")
        
        # Desentrelaçamento GPU
        if self.deinterlace.get() and self.gpu_filters.get():
            filters.append(self.deint_method.get())
        
        # Adicionar filtros ao comando
        if filters:
            cmd_parts.extend(["-vf", ",".join(filters)])
        
        # Codec de vídeo GPU
        encoder = self.video_encoder.get()
        cmd_parts.extend(["-c:v", encoder])
        
        # Configurações do codec GPU
        if 'vaapi' in encoder:
            cmd_parts.extend(["-qp", str(self.video_quality.get())])
            cmd_parts.extend(["-quality", self.video_preset.get()])
        elif 'nvenc' in encoder:
            cmd_parts.extend(["-preset", self.video_preset.get()])
            cmd_parts.extend(["-rc", "vbr"])
            cmd_parts.extend(["-cq", str(self.video_quality.get())])
        elif 'qsv' in encoder:
            cmd_parts.extend(["-global_quality", str(self.video_quality.get())])
            cmd_parts.extend(["-preset", self.video_preset.get()])
        elif 'amf' in encoder:
            cmd_parts.extend(["-quality", self.video_preset.get()])
            cmd_parts.extend(["-qp_i", str(self.video_quality.get())])
            cmd_parts.extend(["-qp_p", str(self.video_quality.get())])
        else:
            # Software fallback
            cmd_parts.extend(["-preset", self.video_preset.get()])
            cmd_parts.extend(["-crf", str(self.video_quality.get())])
        
        # Two-pass para GPU
        if self.two_pass.get() and self.gpu_info['available']:
            cmd_parts.extend(["-pass", "1"])
            cmd_parts.extend(["-passlogfile", f"{output_path}.log"])
        
        # Áudio (cópia para máxima velocidade)
        cmd_parts.extend(["-c:a", "copy"])
        
        # Opções extras do usuário
        extra_cmd = self.ffmpeg_cmd.get("1.0", tk.END).strip()
        if extra_cmd:
            cmd_parts.extend(extra_cmd.split())
        
        # Output
        cmd_parts.append(str(output_path))
        
        return " ".join(cmd_parts)
    
    def start_conversion(self):
        """Inicia a conversão dos vídeos selecionados com GPU"""
        selected_videos = [v for v in self.video_files if v.selected.get()]
        
        if not selected_videos:
            messagebox.showwarning("Aviso", "Nenhum vídeo selecionado para conversão.")
            return
        
        # Mostrar resumo GPU
        gpu_count = sum(1 for v in selected_videos if v.gpu_compatible)
        gpu_percent = (gpu_count / len(selected_videos)) * 100
        
        if not messagebox.askyesno("Confirmar Conversão GPU", 
                                  f"""Iniciar conversão de {len(selected_videos)} vídeos?
                                  
Configurações GPU:
• Codec: {self.video_encoder.get()}
• Qualidade: CRF {self.video_quality.get()}
• Preset: {self.video_preset.get()}
• Filtros GPU: {'Ativados' if self.gpu_filters.get() else 'Desativados'}
• Compatibilidade: {gpu_count}/{len(selected_videos)} vídeos ({gpu_percent:.1f}%)
                                  
Tempo estimado: {len(selected_videos) * 2} minutos"""):
            return
        
        self.total_files = len(selected_videos)
        self.current_file_index = 0
        self.converting = True
        self.start_time = time.time()
        self.main_progress['value'] = 0
        
        # Iniciar thread de conversão GPU
        thread = threading.Thread(target=self.convert_videos_gpu, args=(selected_videos,))
        thread.daemon = True
        thread.start()
    
    def convert_videos_gpu(self, selected_videos):
        """Converte os vídeos selecionados usando GPU"""
        start_time_total = time.time()
        
        for i, video_file in enumerate(selected_videos, 1):
            if not self.converting:
                break
            
            self.current_file_index = i
            video_path = video_file.path
            
            # Determinar caminho de saída
            if self.use_same_folder.get():
                output_dir = video_path.parent
            else:
                output_dir = Path(self.output_folder.get()) if self.output_folder.get() else video_path.parent
            
            output_dir.mkdir(parents=True, exist_ok=True)
            
            # Nome do arquivo de saída com (1)
            stem = video_path.stem
            if "(1)" not in stem:
                output_name = f"{stem}(1).mp4"
            else:
                output_name = f"{stem}.mp4"
            
            output_path = output_dir / output_name
            
            # Atualizar interface
            self.progress_queue.put(("current_file", str(video_path.name)))
            self.progress_queue.put(("update_status", (str(video_path), "Convertendo GPU")))
            
            # Construir comando GPU
            cmd = self.build_gpu_ffmpeg_command(video_path, output_path)
            
            # Executar conversão GPU
            try:
                start_time_file = time.time()
                
                print(f"🚀 Executando comando: {cmd}")
                
                # Executar FFmpeg com GPU
                process = subprocess.Popen(cmd, shell=True, stdout=subprocess.PIPE,
                                         stderr=subprocess.STDOUT, universal_newlines=True)
                
                # Processar saída para estimar progresso
                frame_count = 0
                total_frames = 0
                
                for line in process.stdout:
                    if not self.converting:
                        process.terminate()
                        break
                    
                    # Tentar extrair progresso da saída do FFmpeg
                    if "frame=" in line:
                        match = re.search(r'frame=\s*(\d+)', line)
                        if match:
                            frame_count = int(match.group(1))
                    
                    if "Duration:" in line and total_frames == 0:
                        # Estimar total de frames baseado na duração e FPS
                        match = re.search(r'Duration:\s*(\d+):(\d+):(\d+)', line)
                        if match:
                            hours, minutes, seconds = map(int, match.groups())
                            total_duration = hours * 3600 + minutes * 60 + seconds
                            total_frames = total_duration * 30  # Assumindo 30 FPS
                
                process.wait()
                
                elapsed_file = time.time() - start_time_file
                
                if process.returncode == 0:
                    video_file.status = "Concluído"
                    self.progress_queue.put(("update_status", (str(video_path), "Concluído")))
                    self.progress_queue.put(("success", f"✅ {video_path.name} ({elapsed_file:.1f}s)"))
                else:
                    video_file.status = "Erro"
                    self.progress_queue.put(("update_status", (str(video_path), "Erro")))
                    self.progress_queue.put(("error", f"❌ {video_path.name} (código: {process.returncode})"))
                
            except Exception as e:
                video_file.status = "Erro"
                self.progress_queue.put(("update_status", (str(video_path), "Erro")))
                self.progress_queue.put(("error", f"Exceção: {str(e)}"))
            
            # Atualizar progresso geral
            progress = (i / self.total_files) * 100
            self.progress_queue.put(("main_progress", progress))
            
            # Calcular velocidade média
            elapsed_total = time.time() - start_time_total
            if elapsed_total > 0:
                speed = i / elapsed_total
                self.progress_queue.put(("speed", f"{speed:.1f}x"))
        
        total_time = time.time() - start_time_total
        self.converting = False
        
        # Relatório final
        completed = sum(1 for v in selected_videos if v.status == "Concluído")
        failed = sum(1 for v in selected_videos if v.status == "Erro")
        
        report = f"""
        ⚡ CONVERSÃO GPU CONCLUÍDA ⚡
        
        Total de arquivos: {len(selected_videos)}
        Concluídos com sucesso: {completed}
        Falhas: {failed}
        Tempo total: {total_time:.1f} segundos
        Velocidade média: {len(selected_videos)/total_time:.2f} arquivos/segundo
        
        Arquivos salvos com "(1)" no nome.
        """
        
        self.progress_queue.put(("done", report))
        
        # Atualizar fila
        self.root.after(100, self.update_queue_display)
    
    def update_queue_display(self):
        """Atualiza a exibição da fila após conversão"""
        for item in self.tree.get_children():
            file_name = self.tree.item(item, 'text')
            for video_file in self.video_files:
                if video_file.path.name == file_name:
                    self.tree.set(item, 'status', video_file.status)
                    break
    
    def stop_conversion(self):
        """Para a conversão"""
        self.converting = False
        self.progress_queue.put(("info", "Conversão interrompida pelo usuário"))
    
    def update_progress(self):
        """Atualiza a interface com o progresso atual"""
        try:
            while True:
                msg_type, msg_data = self.progress_queue.get_nowait()
                
                if msg_type == "current_file":
                    self.current_file.config(text=f"Convertendo: {msg_data}")
                
                elif msg_type == "update_status":
                    file_path, status = msg_data
                    file_name = Path(file_path).name
                    for item in self.tree.get_children():
                        if self.tree.item(item, 'text') == file_name:
                            self.tree.set(item, 'status', status)
                            break
                
                elif msg_type == "main_progress":
                    self.main_progress['value'] = msg_data
                    self.progress_percent.config(text=f"{msg_data:.1f}%")
                
                elif msg_type == "speed":
                    self.speed_label.config(text=f"Velocidade: {msg_data}")
                
                elif msg_type == "success":
                    self.current_file.config(text=msg_data, fg=COLORS['success'])
                
                elif msg_type == "error":
                    self.current_file.config(text=msg_data, fg=COLORS['error'])
                
                elif msg_type == "info":
                    self.current_file.config(text=msg_data, fg=COLORS['warning'])
                
                elif msg_type == "done":
                    self.current_file.config(text=msg_data.split('\n')[0], fg=COLORS['success'])
                    self.main_progress['value'] = 100
                    self.progress_percent.config(text="100%")
                    messagebox.showinfo("Conversão Concluída", msg_data)
        
        except queue.Empty:
            pass
        
        # Atualizar tempo
        if self.start_time and self.converting:
            elapsed = time.time() - self.start_time
            elapsed_str = time.strftime("%H:%M:%S", time.gmtime(elapsed))
            self.time_label.config(text=f"Tempo: {elapsed_str}")
            
            # Calcular ETA
            if self.current_file_index > 0:
                avg_time = elapsed / self.current_file_index
                remaining = avg_time * (self.total_files - self.current_file_index)
                eta_str = time.strftime("%H:%M:%S", time.gmtime(remaining))
                self.eta_label.config(text=f"ETA: {eta_str}")
        
        # Agendar próxima atualização
        self.root.after(100, self.update_progress)
    
    def load_settings(self):
        """Carrega configurações salvas"""
        try:
            if os.path.exists('gpu_converter_settings.json'):
                with open('gpu_converter_settings.json', 'r') as f:
                    settings = json.load(f)
                
                # Carregar configurações GPU
                if 'video_encoder' in settings:
                    self.video_encoder.set(settings['video_encoder'])
                if 'video_quality' in settings:
                    self.video_quality.set(settings['video_quality'])
                if 'gpu_filters' in settings:
                    self.gpu_filters.set(settings['gpu_filters'])
                
                print("Configurações GPU carregadas.")
                
        except Exception as e:
            print(f"Erro ao carregar configurações: {e}")
    
    def save_settings(self):
        """Salva configurações atuais"""
        settings = {
            'gpu_type': self.gpu_type.get(),
            'video_encoder': self.video_encoder.get(),
            'video_quality': self.video_quality.get(),
            'video_preset': self.video_preset.get(),
            'gpu_filters': self.gpu_filters.get(),
            'quality_mode': self.quality_mode.get(),
            'gpu_info': self.gpu_info
        }
        
        try:
            with open('gpu_converter_settings.json', 'w') as f:
                json.dump(settings, f, indent=4)
            print("Configurações GPU salvas.")
        except Exception as e:
            print(f"Erro ao salvar configurações: {e}")

def check_ffmpeg_gpu():
    """Verifica se o FFmpeg tem suporte a GPU"""
    try:
        result = subprocess.run(['ffmpeg', '-hwaccels'], 
                               capture_output=True, 
                               text=True, 
                               check=True)
        
        hwaccels = result.stdout.lower()
        supports_gpu = False
        gpu_types = []
        
        if 'vaapi' in hwaccels:
            supports_gpu = True
            gpu_types.append('Intel VAAPI')
        if 'cuda' in hwaccels or 'nvenc' in hwaccels:
            supports_gpu = True
            gpu_types.append('NVIDIA NVENC')
        if 'qsv' in hwaccels:
            supports_gpu = True
            gpu_types.append('Intel QSV')
        if 'amf' in hwaccels:
            supports_gpu = True
            gpu_types.append('AMD AMF')
        if 'videotoolbox' in hwaccels:
            supports_gpu = True
            gpu_types.append('Apple VideoToolbox')
        
        return supports_gpu, gpu_types
        
    except (subprocess.CalledProcessError, FileNotFoundError):
        return False, []

def main():
    # Verificar FFmpeg e suporte a GPU
    try:
        subprocess.run(['ffmpeg', '-version'], 
                      stdout=subprocess.DEVNULL, 
                      stderr=subprocess.DEVNULL, 
                      check=True)
    except:
        print("FFmpeg não encontrado! Instale-o antes de executar.")
        print("Ubuntu/Debian: sudo apt install ffmpeg")
        print("Windows: Baixe de https://ffmpeg.org/")
        sys.exit(1)
    
    # Verificar suporte a GPU
    supports_gpu, gpu_types = check_ffmpeg_gpu()
    
    if supports_gpu:
        print(f"✅ FFmpeg com suporte a GPU detectado: {', '.join(gpu_types)}")
    else:
        print("⚠️  FFmpeg sem suporte a GPU detectado. Usando modo CPU.")
    
    # Criar aplicação
    root = tk.Tk()
    app = VideoConverterApp(root)
    
    # Configurar fechamento
    def on_closing():
        app.save_settings()
        root.quit()
    
    root.protocol("WM_DELETE_WINDOW", on_closing)
    root.mainloop()

if __name__ == "__main__":
    main()