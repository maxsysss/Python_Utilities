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
PAGES_DIR = os.path.join(BASE_DIR, "pages")

ASSETS = {
    "css": "assets/css",
    "js": "assets/js",
    "img": "assets/img",
}

# ================== UI ==================

def set_status(msg):
    status_label.config(text=msg)
    root.update_idletasks()

# ================== UTIL ==================

def precisa_login(soup):
    if soup.find("input", {"type": "password"}):
        return True
    texto = soup.get_text().lower()
    return "login" in texto and "senha" in texto

def slug_from_url(url):
    parsed = urlparse(url)
    name = parsed.path.strip("/").replace("/", "_")
    return name if name else "index"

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
        return os.path.relpath(path, BASE_DIR)
    except:
        return None

def baixar_assets(soup, base_url):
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

# ================== CORE ==================

def extrair_pagina(url):
    os.makedirs(BASE_DIR, exist_ok=True)
    os.makedirs(PAGES_DIR, exist_ok=True)

    options = Options()
    options.binary_location = "/usr/bin/chromium"
    options.add_argument("--window-size=1920,1080")

    driver = webdriver.Chrome(options=options)

    try:
        set_status("Abra o site e faça LOGIN manualmente…")
        driver.get(url)

        messagebox.showinfo(
            "Login necessário",
            "Faça login no sistema.\n"
            "Abra TODOS os menus laterais.\n\n"
            "Depois clique em OK."
        )

        time.sleep(3)

        # ===== Página principal =====
        set_status("Capturando página principal…")
        soup = BeautifulSoup(driver.page_source, "lxml")
        base_url = driver.current_url

        baixar_assets(soup, base_url)

        links = {}

        for a in soup.find_all("a", href=True):
            href = a["href"].strip()
            if href.startswith("#") or href.startswith("javascript"):
                continue

            full = urljoin(base_url, href)

            if urlparse(full).netloc != urlparse(base_url).netloc:
                continue

            slug = slug_from_url(full)
            local_page = f"pages/{slug}.html"

            links[full] = local_page
            a["href"] = local_page

        with open(os.path.join(BASE_DIR, "index.html"), "w", encoding="utf-8") as f:
            f.write(soup.prettify())

        # ===== Subpáginas =====
        for link, local_path in links.items():
            set_status(f"Acessando: {link}")
            driver.get(link)
            time.sleep(2)

            page_soup = BeautifulSoup(driver.page_source, "lxml")

            # 🔐 login assistido
            if precisa_login(page_soup):
                messagebox.showinfo(
                    "Login necessário",
                    f"O sistema pediu login novamente.\n\n"
                    f"Acesse:\n{link}\n\n"
                    "Faça login e clique OK."
                )
                time.sleep(3)
                page_soup = BeautifulSoup(driver.page_source, "lxml")

            baixar_assets(page_soup, driver.current_url)

            # reescreve links internos
            for a in page_soup.find_all("a", href=True):
                full = urljoin(driver.current_url, a["href"])
                if full in links:
                    a["href"] = links[full]

            with open(os.path.join(BASE_DIR, local_path), "w", encoding="utf-8") as f:
                f.write(page_soup.prettify())

        set_status("Concluído ✔")
        messagebox.showinfo(
            "Finalizado",
            "Página principal e subpáginas salvas.\n"
            "Navegação offline funcional."
        )

    except Exception as e:
        messagebox.showerror("Erro", str(e))
    finally:
        driver.quit()

# ================== UI ==================

def iniciar():
    url = entry_url.get().strip()
    if not url.startswith("http"):
        messagebox.showwarning("Aviso", "Informe uma URL válida.")
        return
    threading.Thread(target=extrair_pagina, args=(url,), daemon=True).start()

root = tk.Tk()
root.title("Scraper Autenticado (Educacional)")
root.geometry("650x270")

tk.Label(root, text="URL do site:", font=("Arial", 11)).pack(pady=10)
entry_url = tk.Entry(root, width=80)
entry_url.pack()

tk.Button(
    root,
    text="Logar e Baixar Site Completo",
    command=iniciar,
    bg="#0d6efd",
    fg="white",
    font=("Arial", 11)
).pack(pady=15)

status_label = tk.Label(root, text="Aguardando…", fg="gray")
status_label.pack()

root.mainloop()
