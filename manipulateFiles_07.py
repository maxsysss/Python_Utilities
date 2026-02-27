import os
import shutil
import re
import tkinter as tk
from tkinter import filedialog, messagebox
import unicodedata
from collections import defaultdict
import subprocess
import platform

def normalize_filename(name):
    name = re.sub(r"\d+(?=\.[a-zA-Z0-9]+$)", "", name)
    name = os.path.splitext(name)[0]
    name = name.lower()
    name = unicodedata.normalize('NFD', name)
    name = name.encode('ascii', 'ignore').decode('utf-8')
    name = re.sub(r"[^a-z0-9]", "", name)
    return name

def select_source_folder():
    folder = filedialog.askdirectory()
    if folder:
        source_var.set(folder)
        listar_arquivos_sem_duplicatas_interface()

def select_destination_folder():
    folder = filedialog.askdirectory()
    if folder:
        destination_var.set(folder)

def select_folder_for_renaming():
    folder = filedialog.askdirectory()
    if folder:
        rename_var.set(folder)

def scan_source_files(source):
    source_files = {}
    for root, _, files in os.walk(source):
        for file in files:
            file_path = os.path.join(root, file)
            file_size = os.path.getsize(file_path)
            base_name = normalize_filename(file)
            source_files[file_path] = (base_name, file_size)
    return source_files

def scan_destination_files(destination):
    dest_files = {}
    for root, _, files in os.walk(destination):
        for file in files:
            file_path = os.path.join(root, file)
            base_name = normalize_filename(file)
            if base_name not in dest_files:
                dest_files[base_name] = []
            dest_files[base_name].append(file_path)
    return dest_files

def move_and_replace():
    source = source_var.get()
    destination = destination_var.get()

    if not source or not destination:
        messagebox.showerror("Erro", "Selecione as pastas de origem e destino.")
        return

    source_files = scan_source_files(source)
    dest_files = scan_destination_files(destination)
    moved_files = 0

    for source_file, (base_name, _) in source_files.items():
        if base_name in dest_files:
            for dest_file in dest_files[base_name]:
                dest_folder = os.path.dirname(dest_file)
                new_dest_file = os.path.join(dest_folder, os.path.basename(source_file))
                try:
                    shutil.move(source_file, new_dest_file)
                    moved_files += 1
                except Exception as e:
                    print(f"Erro ao mover {source_file}: {e}")

    if moved_files > 0:
        messagebox.showinfo("Concluído", f"{moved_files} arquivos movidos e substituídos com sucesso!")
        listar_arquivos_sem_duplicatas_interface()
    else:
        messagebox.showwarning("Aviso", "Nenhum arquivo foi movido.")

def remove_duplicates():
    source = source_var.get()
    if not source:
        messagebox.showerror("Erro", "Selecione a pasta de origem.")
        return

    source_files = scan_source_files(source)
    deleted_files = 0
    file_sizes = {}

    for source_file, (_, source_size) in source_files.items():
        if source_size in file_sizes:
            try:
                os.remove(source_file)
                deleted_files += 1
            except Exception as e:
                print(f"Erro ao remover {source_file}: {e}")
        else:
            file_sizes[source_size] = source_file

    if deleted_files > 0:
        messagebox.showinfo("Concluído", f"{deleted_files} arquivos duplicados removidos com sucesso!")
        listar_arquivos_sem_duplicatas_interface()
    else:
        messagebox.showwarning("Aviso", "Nenhum arquivo duplicado foi encontrado.")

def rename_files_remove_numbers():
    source = source_var.get()
    if not source:
        messagebox.showerror("Erro", "Selecione a pasta de origem.")
        return

    renamed_files = 0
    for root, _, files in os.walk(source):
        for file in files:
            new_name = re.sub(r"\d+(?=\.(mp4)$)", "", file)
            if new_name != file:
                old_path = os.path.join(root, file)
                new_path = os.path.join(root, new_name)
                try:
                    os.rename(old_path, new_path)
                    renamed_files += 1
                except Exception as e:
                    print(f"Erro ao renomear {old_path}: {e}")

    if renamed_files > 0:
        messagebox.showinfo("Concluído", f"{renamed_files} arquivos renomeados com sucesso!")
        listar_arquivos_sem_duplicatas_interface()
    else:
        messagebox.showwarning("Aviso", "Nenhum arquivo foi renomeado.")

def rename_files_recursive():
    folder = rename_var.get()
    if not folder:
        messagebox.showerror("Erro", "Selecione a pasta para renomear os arquivos.")
        return

    renamed_files = 0
    for root, _, files in os.walk(folder):
        for file in files:
            new_name = re.sub(r"\d+(?=\.[a-zA-Z0-9]+$)", "", file)
            if new_name != file:
                old_path = os.path.join(root, file)
                new_path = os.path.join(root, new_name)
                try:
                    os.rename(old_path, new_path)
                    renamed_files += 1
                except Exception as e:
                    print(f"Erro ao renomear {old_path}: {e}")

    if renamed_files > 0:
        messagebox.showinfo("Concluído", f"{renamed_files} arquivos renomeados com sucesso!")
    else:
        messagebox.showwarning("Aviso", "Nenhum arquivo foi renomeado.")

def rename_remove_substring():
    folder = rename_var.get()
    substring = substring_var.get()
    if not folder or not substring:
        messagebox.showerror("Erro", "Selecione a pasta e insira a string a ser removida.")
        return

    renamed_files = 0
    for root, _, files in os.walk(folder):
        for file in files:
            new_name = file.replace(substring, "")
            if new_name != file:
                old_path = os.path.join(root, file)
                new_path = os.path.join(root, new_name)
                try:
                    os.rename(old_path, new_path)
                    renamed_files += 1
                except Exception as e:
                    print(f"Erro ao renomear {old_path}: {e}")

    if renamed_files > 0:
        messagebox.showinfo("Concluído", f"{renamed_files} arquivos renomeados removendo a string com sucesso!")
    else:
        messagebox.showwarning("Aviso", "Nenhum arquivo foi renomeado.")

def filter_and_keep_by_substring():
    source = source_var.get()
    substring = keep_substring_var.get().strip().lower()
    if not source or not substring:
        messagebox.showerror("Erro", "Selecione a pasta de origem e insira a string.")
        return

    kept_files = 0
    deleted_files = 0

    for root, _, files in os.walk(source):
        for file in files:
            if file.lower().endswith(".mp4"):
                if substring in file.lower():
                    kept_files += 1
                else:
                    try:
                        os.remove(os.path.join(root, file))
                        deleted_files += 1
                    except Exception as e:
                        print(f"Erro ao remover {file}: {e}")

    messagebox.showinfo("Resultado", f"{kept_files} mantidos.\n{deleted_files} removidos.")
    listar_arquivos_sem_duplicatas_interface()

def count_files_by_extension():
    source = source_var.get()
    if not source:
        messagebox.showerror("Erro", "Selecione a pasta de origem.")
        return

    ext_counts = defaultdict(int)
    total = 0

    for root, _, files in os.walk(source):
        for file in files:
            ext = os.path.splitext(file)[1].lower()
            ext_counts[ext] += 1
            total += 1

    if total == 0:
        messagebox.showinfo("Resultado", "Nenhum arquivo encontrado.")
    else:
        result = [f"{ext if ext else '[sem extensão]'}: {count}" for ext, count in sorted(ext_counts.items())]
        result_str = f"Total de arquivos: {total}\n\n" + "\n".join(result)
        messagebox.showinfo("Contagem de Arquivos", result_str)

def delete_files_by_extension(folder, extension):
    deleted = 0
    for root, _, files in os.walk(folder):
        for file in files:
            if file.endswith(extension):
                try:
                    os.remove(os.path.join(root, file))
                    deleted += 1
                except Exception as e:
                    print(f"Erro ao deletar {file}: {e}")
    messagebox.showinfo("Remoção Concluída", f"{deleted} arquivos '.{extension}' deletados.")
    listar_arquivos_sem_duplicatas_interface()

def delete_files_by_name_substring(folder, substring):
    deleted = 0
    for root, _, files in os.walk(folder):
        for file in files:
            if substring in file:
                try:
                    os.remove(os.path.join(root, file))
                    deleted += 1
                except Exception as e:
                    print(f"Erro ao deletar {file}: {e}")
    messagebox.showinfo("Remoção por Nome", f"{deleted} arquivos contendo '{substring}' foram deletados.")
    listar_arquivos_sem_duplicatas_interface()

def listar_arquivos_sem_duplicatas_interface():
    for widget in frame_lista.winfo_children():
        widget.destroy()

    source = source_var.get()
    if not source or not os.path.isdir(source):
        return

    arquivos_base = set()
    arquivos_duplicados = set()
    arquivos_unicos = []

    for root, _, files in os.walk(source):
        for file in files:
            if file.lower().endswith(".mp4"):
                match = re.match(r"(.+?)\(\d+\)\.mp4$", file)
                full_path = os.path.join(root, file)
                if match:
                    arquivos_duplicados.add(match.group(1) + ".mp4")
                else:
                    arquivos_base.add((file, full_path))

    for arquivo, caminho in sorted(arquivos_base):
        if arquivo not in arquivos_duplicados:
            arquivos_unicos.append((arquivo, caminho))

    if not arquivos_unicos:
        lbl = tk.Label(frame_lista, text="Nenhum arquivo sem duplicata encontrado.")
        lbl.pack()
        return

    canvas = tk.Canvas(frame_lista)
    scrollbar = tk.Scrollbar(frame_lista, orient="vertical", command=canvas.yview)
    scrollable_frame = tk.Frame(canvas)

    scrollable_frame.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
    canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
    canvas.configure(yscrollcommand=scrollbar.set)

    canvas.pack(side="left", fill="both", expand=True)
    scrollbar.pack(side="right", fill="y")

    for arquivo, caminho in arquivos_unicos:
        frame_item = tk.Frame(scrollable_frame)
        frame_item.pack(fill="x", pady=1)

        lbl_nome = tk.Label(frame_item, text=arquivo, anchor="w")
        lbl_nome.pack(side="left", fill="x", expand=True)

        btn_abrir = tk.Button(frame_item, text="Abrir pasta", width=12,
                              command=lambda p=caminho: abrir_pasta_no_explorador(p))
        btn_abrir.pack(side="right")

def abrir_pasta_no_explorador(caminho):
    if platform.system() == "Windows":
        caminho = os.path.normpath(caminho)
        subprocess.run(f'explorer /select,"{caminho}"')
    elif platform.system() == "Darwin":
        subprocess.run(["open", "-R", caminho])
    else:
        dir_path = os.path.dirname(caminho)
        subprocess.run(["xdg-open", dir_path])

def copy_files_by_extension():
    source = source_var.get()
    destination = copy_destination_var.get()
    extension = copy_ext_var.get().strip().lower()

    if not source or not destination or not extension:
        messagebox.showerror("Erro", "Preencha todos os campos: origem, destino e extensão.")
        return

    copied = 0
    for root, _, files in os.walk(source):
        for file in files:
            if file.lower().endswith(extension):
                try:
                    shutil.copy2(os.path.join(root, file), destination)
                    copied += 1
                except Exception as e:
                    print(f"Erro ao copiar {file}: {e}")

    messagebox.showinfo("Cópia concluída", f"{copied} arquivos '.{extension}' copiados com sucesso.")

def select_copy_destination_folder():
    folder = filedialog.askdirectory()
    if folder:
        copy_destination_var.set(folder)

# GUI
tk_root = tk.Tk()
tk_root.title("Gerenciador de Arquivos")
tk_root.geometry("700x800")

source_var = tk.StringVar()
destination_var = tk.StringVar()
rename_var = tk.StringVar()
substring_var = tk.StringVar()
keep_substring_var = tk.StringVar()
delete_ext_var = tk.StringVar()
delete_name_substring_var = tk.StringVar()
copy_ext_var = tk.StringVar()
copy_destination_var = tk.StringVar()

tk.Label(tk_root, text="Pasta de Origem:").pack()
tk.Entry(tk_root, textvariable=source_var, width=60).pack()
tk.Button(tk_root, text="Selecionar", command=select_source_folder).pack()

tk.Label(tk_root, text="Pasta de Destino:").pack()
tk.Entry(tk_root, textvariable=destination_var, width=60).pack()
tk.Button(tk_root, text="Selecionar", command=select_destination_folder).pack()

tk.Button(tk_root, text="Mover e Substituir", command=move_and_replace).pack(pady=5)
tk.Button(tk_root, text="Remover Duplicados", command=remove_duplicates).pack(pady=5)
tk.Button(tk_root, text="Renomear (Remover Números)", command=rename_files_remove_numbers).pack(pady=5)

tk.Label(tk_root, text="Pasta para Renomear Recursivamente:").pack()
tk.Entry(tk_root, textvariable=rename_var, width=60).pack()
tk.Button(tk_root, text="Selecionar", command=select_folder_for_renaming).pack()
tk.Button(tk_root, text="Renomear Arquivos (Recursivo)", command=rename_files_recursive).pack(pady=5)

tk.Label(tk_root, text="Remover parte do nome:").pack()
tk.Entry(tk_root, textvariable=substring_var, width=60).pack()
tk.Button(tk_root, text="Remover string dos nomes", command=rename_remove_substring).pack(pady=5)

tk.Label(tk_root, text="Manter arquivos .mp4 que contenham:").pack()
tk.Entry(tk_root, textvariable=keep_substring_var, width=60).pack()
tk.Button(tk_root, text="Filtrar e manter arquivos", command=filter_and_keep_by_substring).pack(pady=5)

tk.Button(tk_root, text="Contar Arquivos por Extensão", command=count_files_by_extension).pack(pady=10)

tk.Label(tk_root, text="Extensão a deletar (ex: .txt):").pack()
tk.Entry(tk_root, textvariable=delete_ext_var, width=60).pack()
tk.Button(tk_root, text="Deletar por Extensão", command=lambda: delete_files_by_extension(source_var.get(), delete_ext_var.get())).pack(pady=5)

tk.Label(tk_root, text="Parte do nome a deletar:").pack()
tk.Entry(tk_root, textvariable=delete_name_substring_var, width=60).pack()
tk.Button(tk_root, text="Deletar Arquivos por Nome", command=lambda: delete_files_by_name_substring(source_var.get(), delete_name_substring_var.get())).pack(pady=5)

tk.Label(tk_root, text="Extensão a copiar (ex: .mp4):").pack()
tk.Entry(tk_root, textvariable=copy_ext_var, width=60).pack()
tk.Label(tk_root, text="Destino da cópia:").pack()
tk.Entry(tk_root, textvariable=copy_destination_var, width=60).pack()
tk.Button(tk_root, text="Selecionar pasta de destino", command=select_copy_destination_folder).pack()
tk.Button(tk_root, text="Copiar Arquivos por Extensão", command=copy_files_by_extension).pack(pady=5)

tk.Button(tk_root, text="Listar Vídeos sem Duplicatas (mp4)", command=listar_arquivos_sem_duplicatas_interface).pack(pady=5)

frame_lista = tk.Frame(tk_root)
frame_lista.pack(fill="both", expand=True, pady=10)

if source_var.get():
    listar_arquivos_sem_duplicatas_interface()

tk_root.mainloop()
