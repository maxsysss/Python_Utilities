import os
import time
import threading
import requests
import tkinter as tk
from tkinter import messagebox
from urllib.parse import urljoin, urlparse
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from bs4 import BeautifulSoup

BASE_DIR = "site_extraido"

def set_status(msg):
    status_label.config(text=msg)
    root.update_idletasks()

def extrair_pagina(url):
    os.makedirs(BASE_DIR, exist_ok=True)

    options = Options()
    options.binary_location = "/usr/bin/chromium"
    options.add_argument("--window-size=1920,1080")

    driver = webdriver.Chrome(options=options)

    try:
        set_status("Abra o site e faça LOGIN manualmente...")
        driver.get(url)

        messagebox.showinfo(
            "Login necessário",
            "Faça login no site.\n"
            "Navegue até a página com menus e sidebar.\n"
            "Depois clique em OK."
        )

        set_status("Capturando DOM autenticado...")
        time.sleep(3)

        soup = BeautifulSoup(driver.page_source, "lxml")

        set_status("Salvando HTML final...")
        with open(os.path.join(BASE_DIR, "index.html"), "w", encoding="utf-8") as f:
            f.write(soup.prettify())

        set_status("Concluído ✔")
        messagebox.showinfo(
            "Finalizado",
            "HTML autenticado salvo.\n"
            "Menus e layout estão congelados."
        )

    except Exception as e:
        messagebox.showerror("Erro", str(e))
    finally:
        driver.quit()

def iniciar():
    url = entry_url.get().strip()
    if not url.startswith("http"):
        messagebox.showwarning("Aviso", "Informe uma URL válida.")
        return
    threading.Thread(target=extrair_pagina, args=(url,), daemon=True).start()

# ===== UI =====

root = tk.Tk()
root.title("Scraper Autenticado (Educacional)")
root.geometry("600x230")

tk.Label(root, text="URL do site:", font=("Arial", 11)).pack(pady=10)
entry_url = tk.Entry(root, width=70)
entry_url.pack()

tk.Button(
    root,
    text="Abrir e Capturar Página Logada",
    command=iniciar,
    bg="#0d6efd",
    fg="white",
    font=("Arial", 11)
).pack(pady=15)

status_label = tk.Label(root, text="Aguardando...", fg="gray")
status_label.pack()

root.mainloop()
