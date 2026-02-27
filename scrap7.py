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
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from bs4 import BeautifulSoup

# ================== PASTA DINÂMICA ==================

def next_base_dir():
    i = 1
    while os.path.exists(f"site_extraido_{i}"):
        i += 1
    return f"site_extraido_{i}"

BASE_DIR = next_base_dir()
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
    p = urlparse(url)
    name = p.path.strip("/").replace("/", "_")
    return name if name else "index"

def save_file(url, folder):
    try:
        os.makedirs(folder, exist_ok=True)
        name = os.path.basename(urlparse(url).path)
        if not name:
            name = str(abs(hash(url)))
        path = os.path.join(folder, name)

        if not os.path.exists(path):
            r = requests.get(url, timeout=20)
            if r.ok:
                with open(path, "wb") as f:
                    f.write(r.content)
        return os.path.relpath(path, BASE_DIR)
    except:
        return None

def baixar_assets(soup, base_url):
    for tag in soup.find_all("link", rel="stylesheet"):
        href = tag.get("href")
        if href:
            local = save_file(urljoin(base_url, href),
                              os.path.join(BASE_DIR, ASSETS["css"]))
            if local:
                tag["href"] = local

    for tag in soup.find_all("script", src=True):
        src = tag["src"]
        local = save_file(urljoin(base_url, src),
                          os.path.join(BASE_DIR, ASSETS["js"]))
        if local:
            tag["src"] = local

    for tag in soup.find_all("img", src=True):
        src = tag["src"]
        local = save_file(urljoin(base_url, src),
                          os.path.join(BASE_DIR, ASSETS["img"]))
        if local:
            tag["src"] = local

# ================== ESPERA REAL DE RENDER ==================

def aguardar_render(driver, timeout=20):
    WebDriverWait(driver, timeout).until(
        EC.presence_of_element_located((By.TAG_NAME, "body"))
    )

    # espera menus / layout
    for tag in ["nav", "aside", "header"]:
        try:
            WebDriverWait(driver, 5).until(
                EC.presence_of_element_located((By.TAG_NAME, tag))
            )
            break
        except:
            pass

    # scroll para ativar lazy-load
    driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
    time.sleep(1)
    driver.execute_script("window.scrollTo(0, 0);")
    time.sleep(1)

# ================== CORE ==================

def extrair_pagina(url):
    os.makedirs(BASE_DIR, exist_ok=True)
    os.makedirs(PAGES_DIR, exist_ok=True)

    options = Options()
    options.binary_location = "/usr/bin/chromium"
    options.add_argument("--window-size=1920,1080")

    driver = webdriver.Chrome(options=options)

    try:
        set_status("Faça LOGIN e abra os menus…")
        driver.get(url)

        messagebox.showinfo(
            "Login",
            "Faça login no sistema\n"
            "Abra TODOS os menus laterais\n\n"
            "Clique OK para iniciar o scrap"
        )

        aguardar_render(driver)

        # ===== Página principal =====
        set_status("Salvando página principal…")
        soup = BeautifulSoup(driver.page_source, "lxml")
        base_url = driver.current_url

        baixar_assets(soup, base_url)

        links = {}

        for a in soup.find_all("a", href=True):
            href = a["href"]
            if href.startswith("#") or href.startswith("javascript"):
                continue

            full = urljoin(base_url, href)
            if urlparse(full).netloc != urlparse(base_url).netloc:
                continue

            slug = slug_from_url(full)
            local = f"pages/{slug}.html"
            links[full] = local
            a["href"] = local

        with open(os.path.join(BASE_DIR, "index.html"), "w", encoding="utf-8") as f:
            f.write(soup.prettify())

        # ===== Subpáginas =====
        for link, local_path in links.items():
            set_status(f"Renderizando: {link}")
            driver.get(link)

            aguardar_render(driver)

            page_soup = BeautifulSoup(driver.page_source, "lxml")

            if precisa_login(page_soup):
                messagebox.showinfo(
                    "Login necessário",
                    f"O sistema pediu login novamente.\n\n{link}"
                )
                aguardar_render(driver)
                page_soup = BeautifulSoup(driver.page_source, "lxml")

            baixar_assets(page_soup, driver.current_url)

            for a in page_soup.find_all("a", href=True):
                full = urljoin(driver.current_url, a["href"])
                if full in links:
                    a["href"] = links[full]

            with open(os.path.join(BASE_DIR, local_path), "w", encoding="utf-8") as f:
                f.write(page_soup.prettify())

        set_status("Concluído ✔")
        messagebox.showinfo(
            "Finalizado",
            f"Extração concluída em:\n{BASE_DIR}"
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
root.geometry("680x280")

tk.Label(root, text="URL do site:", font=("Arial", 11)).pack(pady=10)
entry_url = tk.Entry(root, width=85)
entry_url.pack()

tk.Button(
    root,
    text="Logar e Baixar Site Offline",
    command=iniciar,
    bg="#0d6efd",
    fg="white",
    font=("Arial", 11)
).pack(pady=15)

status_label = tk.Label(root, text="Aguardando…", fg="gray")
status_label.pack()

root.mainloop()
