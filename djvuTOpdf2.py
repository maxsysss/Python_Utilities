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
        saida_var.set(os.path.splitext(arquivo)[0] + "_OCR.pdf")

def escolher_saida():
    arquivo = filedialog.asksaveasfilename(
        title="Salvar PDF como",
        defaultextension=".pdf",
        filetypes=[("Arquivos PDF", "*.pdf")]
    )
    if arquivo:
        saida_var.set(arquivo)

def iniciar_conversao():
    if not entrada_var.get() or not saida_var.get():
        messagebox.showerror("Erro", "Selecione o arquivo de entrada e saída.")
        return

    thread = threading.Thread(target=executar_conversao)
    thread.start()

def executar_conversao():
    entrada = entrada_var.get()
    saida_final = saida_var.get()
    pdf_temp = "temp_sem_ocr.pdf"

    try:
        botao_converter.config(state="disabled")
        status_var.set("Convertendo DJVU para PDF...")
        progress_bar.start(10)

        # Etapa 1: DJVU → PDF
        comando_ddjvu = ["ddjvu", "-format=pdf", entrada, pdf_temp]
        subprocess.run(comando_ddjvu, check=True, stderr=subprocess.DEVNULL)

        status_var.set("Aplicando OCR (pode demorar)...")

        # Etapa 2: Aplicar OCR
        comando_ocr = [
            "ocrmypdf",
            "-l", "por",      # idioma português
            "--optimize", "1",
            pdf_temp,
            saida_final
        ]
        subprocess.run(comando_ocr, check=True)

        progress_bar.stop()
        progress_bar["value"] = 100
        status_var.set("Conversão com OCR concluída!")
        messagebox.showinfo("Sucesso", "PDF pesquisável criado com sucesso!")

    except FileNotFoundError as e:
        progress_bar.stop()
        status_var.set("Erro: dependência não encontrada.")
        messagebox.showerror("Erro", str(e))

    except subprocess.CalledProcessError:
        progress_bar.stop()
        status_var.set("Erro na conversão.")
        messagebox.showerror("Erro", "Falha durante a conversão ou OCR.")

    finally:
        if os.path.exists(pdf_temp):
            os.remove(pdf_temp)
        botao_converter.config(state="normal")

# Interface
root = tk.Tk()
root.title("Conversor DJVU → PDF com OCR")
root.geometry("550x320")
root.resizable(False, False)

entrada_var = tk.StringVar()
saida_var = tk.StringVar()
status_var = tk.StringVar(value="Aguardando...")

tk.Label(root, text="Arquivo DJVU:", font=("Arial", 10, "bold")).pack(pady=(15, 0))
tk.Entry(root, textvariable=entrada_var, width=70).pack()
tk.Button(root, text="Selecionar Arquivo", command=escolher_arquivo).pack(pady=5)

tk.Label(root, text="Salvar PDF com OCR:", font=("Arial", 10, "bold")).pack(pady=(10, 0))
tk.Entry(root, textvariable=saida_var, width=70).pack()
tk.Button(root, text="Escolher Destino", command=escolher_saida).pack(pady=5)

botao_converter = tk.Button(
    root,
    text="Iniciar Conversão com OCR",
    command=iniciar_conversao,
    bg="#2E8B57",
    fg="white",
    font=("Arial", 10, "bold"),
    height=2
)
botao_converter.pack(pady=15)

progress_bar = ttk.Progressbar(root, mode="indeterminate", length=450)
progress_bar.pack(pady=5)

tk.Label(root, textvariable=status_var).pack(pady=5)

root.mainloop()