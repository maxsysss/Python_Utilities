import os
import time
import threading
import requests
import tkinter as tk
from tkinter import messagebox
from urllib.parse import urljoin, urlparse
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from bs4 import BeautifulSoup


def set_status(text):
    status_label.config(text=text)
    root.update_idletasks()


def baixar_arquivo(url, caminho):
    try:
        r = requests.get(url, timeout=10)
        if r.status_code == 200:
            with open(caminho, "wb") as f:
                f.write(r.content)
    except:
        pass


def extrair_pagina(url):
    pasta = "site_extraido"
    css_dir = os.path.join(pasta, "css")
    js_dir = os.path.join(pasta, "js")
    img_dir = os.path.join(pasta, "img")

    for d in [pasta, css_dir, js_dir, img_dir]:
        os.makedirs(d, exist_ok=True)

    set_status("Iniciando Chromium...")

    chrome_options = Options()
    chrome_options.binary_location = "/usr/bin/chromium"
    chrome_options.add_argument("--window-size=1920,1080")

    driver = webdriver.Chrome(options=chrome_options)

    try:
        set_status("Carregando página (JS)...")
        driver.get(url)
        time.sleep(5)

        soup = BeautifulSoup(driver.page_source, "html.parser")

        # -------- CSS --------
        set_status("Baixando CSS...")
        for link in soup.find_all("link", rel="stylesheet"):
            href = link.get("href")
            if not href:
                continue

            css_url = urljoin(url, href)
            nome = os.path.basename(urlparse(css_url).path) or "style.css"
            caminho = os.path.join(css_dir, nome)

            baixar_arquivo(css_url, caminho)
            link["href"] = f"css/{nome}"

        # -------- JS --------
        set_status("Baixando JavaScript...")
        for script in soup.find_all("script", src=True):
            src = script.get("src")
            js_url = urljoin(url, src)
            nome = os.path.basename(urlparse(js_url).path) or "script.js"
            caminho = os.path.join(js_dir, nome)

            baixar_arquivo(js_url, caminho)
            script["src"] = f"js/{nome}"

        # -------- IMAGENS --------
        set_status("Baixando imagens...")
        for img in soup.find_all("img", src=True):
            src = img.get("src")
            img_url = urljoin(url, src)
            nome = os.path.basename(urlparse(img_url).path)

            if not nome:
                continue

            caminho = os.path.join(img_dir, nome)
            baixar_arquivo(img_url, caminho)
            img["src"] = f"img/{nome}"

        # -------- SALVAR HTML FINAL --------
        set_status("Salvando HTML final...")
        with open(os.path.join(pasta, "index.html"), "w", encoding="utf-8") as f:
            f.write(soup.prettify())

        set_status("Finalizado ✔")
        messagebox.showinfo(
            "Concluído",
            "Layout extraído com sucesso!\nAbra index.html offline."
        )

    except Exception as e:
        set_status("Erro ❌")
        messagebox.showerror("Erro", str(e))

    finally:
        driver.quit()


def iniciar():
    url = entry_url.get().strip()
    if not url.startswith("http"):
        messagebox.showwarning("Aviso", "Informe uma URL válida.")
        return

    threading.Thread(target=extrair_pagina, args=(url,), daemon=True).start()


# ================= INTERFACE =================

root = tk.Tk()
root.title("Scraper com Layout (Educacional)")
root.geometry("600x240")

tk.Label(root, text="URL do site:", font=("Arial", 11)).pack(pady=10)

entry_url = tk.Entry(root, width=70)
entry_url.pack()

tk.Button(
    root,
    text="Extrair Página + Layout",
    command=iniciar,
    bg="#2c7be5",
    fg="white",
    font=("Arial", 11)
).pack(pady=15)

status_label = tk.Label(root, text="Aguardando...", fg="gray")
status_label.pack()

root.mainloop()
