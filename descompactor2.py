import os
import threading
import subprocess
import json
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

CONFIG_FILE = "config_descompactador.json"
EXTENSOES = (".zip", ".rar", ".7z")

# ---------------- CONFIG ----------------
def carregar_config():
    if os.path.exists(CONFIG_FILE):
        with open(CONFIG_FILE, "r") as f:
            return json.load(f)
    return {"senhas": [], "ultimo_path": ""}

def salvar_config(config):
    with open(CONFIG_FILE, "w") as f:
        json.dump(config, f, indent=2)

# ---------------- APP ----------------
class App:

    def __init__(self, root):
        self.root = root
        self.root.title("Descompactador Inteligente")
        self.root.geometry("1000x650")

        self.config = carregar_config()
        self.senhas = self.config.get("senhas", [])
        self.ultimo_path = self.config.get("ultimo_path", "")
        self.ignorar_existentes = None

        self.criar_interface()

        if self.ultimo_path and os.path.exists(self.ultimo_path):
            self.carregar_arvore(self.ultimo_path)

    # ---------------- UI ----------------
    def criar_interface(self):

        main_frame = ttk.Frame(self.root)
        main_frame.pack(fill="both", expand=True)

        # -------- LADO ESQUERDO (ÁRVORE) --------
        frame_tree = ttk.Frame(main_frame, width=300)
        frame_tree.pack(side="left", fill="y")

        ttk.Button(frame_tree, text="Selecionar Pasta Base", command=self.selecionar_pasta_base).pack(fill="x")

        self.tree = ttk.Treeview(frame_tree)
        self.tree.pack(fill="both", expand=True)
        self.tree.bind("<<TreeviewOpen>>", self.expandir_no)

        # -------- LADO DIREITO --------
        frame_right = ttk.Frame(main_frame)
        frame_right.pack(side="right", fill="both", expand=True)

        ttk.Button(frame_right, text="Escanear Pasta Selecionada", command=self.scanear).pack(pady=5)

        self.lista = tk.Listbox(frame_right, selectmode=tk.MULTIPLE)
        self.lista.pack(fill="both", expand=True, padx=10)

        frame_senha = ttk.Frame(frame_right)
        frame_senha.pack(fill="x", padx=10, pady=5)

        ttk.Label(frame_senha, text="Senha:").pack(side="left")
        self.combo_senha = ttk.Combobox(frame_senha, values=self.senhas)
        self.combo_senha.pack(side="left", fill="x", expand=True, padx=5)
        ttk.Button(frame_senha, text="Salvar Senha", command=self.salvar_senha).pack(side="left")

        ttk.Button(frame_right, text="Descompactar Selecionados", command=self.iniciar_descompactacao).pack(pady=10)

        self.frame_progresso = ttk.Frame(frame_right)
        self.frame_progresso.pack(fill="x", padx=10, pady=5)

    # ---------------- ÁRVORE ----------------
    def selecionar_pasta_base(self):
        pasta = filedialog.askdirectory()
        if pasta:
            self.carregar_arvore(pasta)
            self.config["ultimo_path"] = pasta
            salvar_config(self.config)

    def carregar_arvore(self, caminho):
        self.tree.delete(*self.tree.get_children())

        nome = os.path.basename(caminho.rstrip(os.sep)) or caminho
        node = self.tree.insert("", "end", text=nome, values=[caminho])

        self.tree.insert(node, "end")
        self.tree.item(node, open=True)

    def expandir_no(self, event):
        node = self.tree.focus()
        path = self.tree.item(node)["values"][0]

        self.tree.delete(*self.tree.get_children(node))

        try:
            for p in os.listdir(path):
                full = os.path.join(path, p)
                if os.path.isdir(full):
                    new_node = self.tree.insert(
                        node,
                        "end",
                        text=p,          # apenas nome da pasta
                        values=[full]    # caminho completo interno
                    )
                    self.tree.insert(new_node, "end")
        except PermissionError:
            pass

    # ---------------- SCAN ----------------
    def scanear(self):
        self.lista.delete(0, tk.END)
        selected = self.tree.focus()
        if not selected:
            return

        pasta = self.tree.item(selected)["values"][0]

        for root, dirs, files in os.walk(pasta):
            for f in files:
                if f.lower().endswith(EXTENSOES):
                    self.lista.insert(tk.END, os.path.join(root, f))

    # ---------------- SENHAS ----------------
    def salvar_senha(self):
        senha = self.combo_senha.get()
        if senha and senha not in self.senhas:
            self.senhas.append(senha)
            self.config["senhas"] = self.senhas
            salvar_config(self.config)
            self.combo_senha["values"] = self.senhas
            messagebox.showinfo("OK", "Senha salva!")

    # ---------------- EXTRAÇÃO ----------------
    def iniciar_descompactacao(self):
        arquivos = [self.lista.get(i) for i in self.lista.curselection()]
        if not arquivos:
            messagebox.showwarning("Aviso", "Selecione arquivos.")
            return

        thread = threading.Thread(target=self.descompactar, args=(arquivos,))
        thread.start()

    def descompactar(self, arquivos):
        senha = self.combo_senha.get()

        for widget in self.frame_progresso.winfo_children():
            widget.destroy()

        for arquivo in arquivos:
            nome = os.path.splitext(os.path.basename(arquivo))[0]
            destino = os.path.join(os.path.dirname(arquivo), nome)

            if os.path.exists(destino):
                if self.ignorar_existentes is None:
                    resp = messagebox.askyesno(
                        "Duplicado",
                        "Pastas já existem. Ignorar sobrescrita?"
                    )
                    self.ignorar_existentes = resp

                if self.ignorar_existentes:
                    destino = self.gerar_nome_unico(destino)

            os.makedirs(destino, exist_ok=True)

            label = ttk.Label(self.frame_progresso, text=f"Processando: {os.path.basename(arquivo)}")
            label.pack(anchor="w")

            barra = ttk.Progressbar(self.frame_progresso, mode="indeterminate")
            barra.pack(fill="x", pady=2)
            barra.start()

            self.executar_comando(arquivo, destino, senha)

            barra.stop()
            label.config(text=f"Concluído: {os.path.basename(arquivo)}")

        messagebox.showinfo("Finalizado", "Processo concluído.")

    def gerar_nome_unico(self, caminho):
        base = caminho
        contador = 1
        while os.path.exists(caminho):
            caminho = f"{base}_{contador}"
            contador += 1
        return caminho

    def executar_comando(self, arquivo, destino, senha):
        ext = arquivo.lower()

        if ext.endswith(".zip"):
            cmd = ["unzip", "-o"]
            if senha:
                cmd += ["-P", senha]
            cmd += [arquivo, "-d", destino]

        elif ext.endswith(".rar"):
            cmd = ["unrar", "x", "-o+"]
            if senha:
                cmd += [f"-p{senha}"]
            else:
                cmd += ["-p-"]
            cmd += [arquivo, destino]

        elif ext.endswith(".7z"):
            cmd = ["7z", "x", "-y"]
            if senha:
                cmd += [f"-p{senha}"]
            cmd += [arquivo, f"-o{destino}"]
        else:
            return

        subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

# ---------------- MAIN ----------------
if __name__ == "__main__":
    root = tk.Tk()
    style = ttk.Style()
    style.theme_use("clam")
    App(root)
    root.mainloop()