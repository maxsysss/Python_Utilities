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
ASSETS = {
    "css": "assets/css",
    "js": "assets/js",
    "img": "assets/img",
    "font": "assets/fonts"
}

def set_status(msg):
    status_label.config(text=msg)
    root.update_idletasks()

def save_file(url, folder):
    try:
        os.makedirs(folder, exist_ok=True)
        name = os.path.basename(urlparse(url).path)
        if not name:
            name = str(abs(hash(url)))
        path = os.path.join(folder, name)

        if not os.path.exists(path):
            r = requests.get(url, timeout=15)
            if r.ok:
                with open(path, "wb") as f:
                    f.write(r.content)
        return path.replace(BASE_DIR + "/", "")
    except:
        return None

def extrair_pagina(url):
    os.makedirs(BASE_DIR, exist_ok=True)

    options = Options()
    options.binary_location = "/usr/bin/chromium"
    options.add_argument("--window-size=1920,1080")

    driver = webdriver.Chrome(options=options)

    try:
        set_status("Abra o site e faça LOGIN manualmente…")
        driver.get(url)

        messagebox.showinfo(
            "Login necessário",
            "Faça login e navegue até a página COMPLETA.\n"
            "Espere tudo carregar.\n\nClique OK para capturar."
        )

        time.sleep(3)

        set_status("Capturando DOM renderizado…")
        soup = BeautifulSoup(driver.page_source, "lxml")

        base_url = driver.current_url

        set_status("Baixando assets…")

        # CSS
        for tag in soup.find_all("link", rel="stylesheet"):
            href = tag.get("href")
            if href:
                full = urljoin(base_url, href)
                local = save_file(full, os.path.join(BASE_DIR, ASSETS["css"]))
                if local:
                    tag["href"] = local

        # JS
        for tag in soup.find_all("script", src=True):
            src = tag["src"]
            full = urljoin(base_url, src)
            local = save_file(full, os.path.join(BASE_DIR, ASSETS["js"]))
            if local:
                tag["src"] = local

        # Imagens
        for tag in soup.find_all("img", src=True):
            src = tag["src"]
            full = urljoin(base_url, src)
            local = save_file(full, os.path.join(BASE_DIR, ASSETS["img"]))
            if local:
                tag["src"] = local

        set_status("Salvando HTML final…")
        with open(os.path.join(BASE_DIR, "index.html"), "w", encoding="utf-8") as f:
            f.write(soup.prettify())

        set_status("Concluído ✔")
        messagebox.showinfo(
            "Finalizado",
            "Página congelada com layout completo.\n"
            "Abra index.html localmente."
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
root.geometry("620x250")

tk.Label(root, text="URL do site:", font=("Arial", 11)).pack(pady=10)
entry_url = tk.Entry(root, width=75)
entry_url.pack()

tk.Button(
    root,
    text="Abrir, Logar e Congelar Página",
    command=iniciar,
    bg="#0d6efd",
    fg="white",
    font=("Arial", 11)
).pack(pady=15)

status_label = tk.Label(root, text="Aguardando…", fg="gray")
status_label.pack()

root.mainloop()
