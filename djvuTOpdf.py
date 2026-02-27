import os
import subprocess
import threading
import tkinter as tk
from tkinter import filedialog, messagebox
from tkinter import ttk

def escolher_arquivo():
    arquivo = filedialog.askopenfilename(
        title="Selecione um arquivo DJVU",
        filetypes=[("Arquivos DJVU", "*.djvu")]
    )
    if arquivo:
        entrada_var.set(arquivo)
        saida_var.set(os.path.splitext(arquivo)[0] + ".pdf")

def escolher_saida():
    arquivo = filedialog.asksaveasfilename(
        title="Salvar PDF como",
        defaultextension=".pdf",
        filetypes=[("Arquivos PDF", "*.pdf")]
    )
    if arquivo:
        saida_var.set(arquivo)

def converter():
    entrada = entrada_var.get()
    saida = saida_var.get()

    if not entrada or not saida:
        messagebox.showerror("Erro", "Selecione o arquivo de entrada e saída.")
        return

    thread = threading.Thread(target=executar_conversao)
    thread.start()

def executar_conversao():
    entrada = entrada_var.get()
    saida = saida_var.get()

    try:
        botao_converter.config(state="disabled")
        status_var.set("Convertendo...")
        progress_bar.start(10)

        comando = ["ddjvu", "-format=pdf", entrada, saida]
        subprocess.run(comando, check=True)

        progress_bar.stop()
        progress_bar["value"] = 100
        status_var.set("Conversão concluída com sucesso!")
        messagebox.showinfo("Sucesso", "Arquivo convertido com sucesso!")

    except FileNotFoundError:
        progress_bar.stop()
        status_var.set("Erro: ddjvu não encontrado.")
        messagebox.showerror(
            "Erro",
            "O comando 'ddjvu' não foi encontrado.\nInstale o DjVuLibre no sistema."
        )
    except subprocess.CalledProcessError:
        progress_bar.stop()
        status_var.set("Erro na conversão.")
        messagebox.showerror("Erro", "Falha durante a conversão.")
    finally:
        botao_converter.config(state="normal")

# Interface gráfica
root = tk.Tk()
root.title("Conversor DJVU para PDF")
root.geometry("520x300")
root.resizable(False, False)

entrada_var = tk.StringVar()
saida_var = tk.StringVar()
status_var = tk.StringVar(value="Aguardando...")

tk.Label(root, text="Arquivo DJVU:", font=("Arial", 10, "bold")).pack(pady=(15, 0))
tk.Entry(root, textvariable=entrada_var, width=65).pack()
tk.Button(root, text="Selecionar Arquivo", command=escolher_arquivo).pack(pady=5)

tk.Label(root, text="Salvar como PDF:", font=("Arial", 10, "bold")).pack(pady=(10, 0))
tk.Entry(root, textvariable=saida_var, width=65).pack()
tk.Button(root, text="Escolher Destino", command=escolher_saida).pack(pady=5)

botao_converter = tk.Button(
    root,
    text="Iniciar Conversão",
    command=converter,
    bg="#4CAF50",
    fg="white",
    font=("Arial", 10, "bold"),
    height=2
)
botao_converter.pack(pady=15)

progress_bar = ttk.Progressbar(root, mode="indeterminate", length=400)
progress_bar.pack(pady=5)

tk.Label(root, textvariable=status_var).pack(pady=5)

root.mainloop()