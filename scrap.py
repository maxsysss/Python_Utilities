import os
import time
import threading
import tkinter as tk
from tkinter import messagebox
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By


def set_status(text):
    status_label.config(text=text)
    root.update_idletasks()


def extrair_pagina(url):
    pasta_saida = "site_extraido"
    os.makedirs(pasta_saida, exist_ok=True)

    set_status("Configurando Chromium...")

    chrome_options = Options()
    chrome_options.binary_location = "/usr/bin/chromium"
    chrome_options.add_argument("--disable-gpu")
    chrome_options.add_argument("--window-size=1920,1080")
    chrome_options.add_argument("--no-sandbox")
    chrome_options.add_argument("--disable-dev-shm-usage")
    # chrome_options.add_argument("--headless=new")  # opcional

    driver = None

    try:
        # 🔥 Selenium Manager faz tudo sozinho
        driver = webdriver.Chrome(options=chrome_options)

        set_status("Carregando página (JS)...")
        driver.get(url)
        time.sleep(5)

        set_status("Salvando HTML renderizado...")
        with open(os.path.join(pasta_saida, "index.html"), "w", encoding="utf-8") as f:
            f.write(driver.page_source)

        set_status("Extraindo links...")
        with open(os.path.join(pasta_saida, "links.txt"), "w") as f:
            for a in driver.find_elements(By.TAG_NAME, "a"):
                href = a.get_attribute("href")
                if href:
                    f.write(href + "\n")

        set_status("Extraindo scripts JS...")
        with open(os.path.join(pasta_saida, "scripts.txt"), "w") as f:
            for s in driver.find_elements(By.TAG_NAME, "script"):
                src = s.get_attribute("src")
                if src:
                    f.write(src + "\n")

        set_status("Extraindo CSS...")
        with open(os.path.join(pasta_saida, "css.txt"), "w") as f:
            for css in driver.find_elements(By.XPATH, "//link[@rel='stylesheet']"):
                href = css.get_attribute("href")
                if href:
                    f.write(href + "\n")

        set_status("Extraindo imagens...")
        with open(os.path.join(pasta_saida, "imagens.txt"), "w") as f:
            for img in driver.find_elements(By.TAG_NAME, "img"):
                src = img.get_attribute("src")
                if src:
                    f.write(src + "\n")

        set_status("Finalizado ✔")
        messagebox.showinfo("Concluído", "Extração concluída com sucesso!")

    except Exception as e:
        set_status("Erro ❌")
        messagebox.showerror("Erro", str(e))

    finally:
        if driver:
            driver.quit()


def iniciar_extracao():
    url = entry_url.get().strip()
    if not url.startswith("http"):
        messagebox.showwarning("Aviso", "Informe uma URL válida.")
        return

    threading.Thread(
        target=extrair_pagina,
        args=(url,),
        daemon=True
    ).start()


# ================= INTERFACE =================

root = tk.Tk()
root.title("Scraper JS Educacional (Chromium)")
root.geometry("580x230")

tk.Label(root, text="URL do site:", font=("Arial", 11)).pack(pady=10)

entry_url = tk.Entry(root, width=68)
entry_url.pack()

tk.Button(
    root,
    text="Extrair Página",
    command=iniciar_extracao,
    bg="#2c7be5",
    fg="white",
    font=("Arial", 11)
).pack(pady=15)

status_label = tk.Label(root, text="Aguardando...", fg="gray")
status_label.pack()

root.mainloop()
