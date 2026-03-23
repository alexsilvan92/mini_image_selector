import tkinter as tk
from tkinter import ttk
from PIL import Image, ImageTk
import requests
from bs4 import BeautifulSoup
from io import BytesIO
import json
import urllib.parse
from pathlib import Path
from datetime import datetime

products_file = "products.json"
BASE_OUTPUT = "accepted.json"

with open(products_file, "r", encoding="utf-8") as f:
    products = json.load(f)


def resolve_output_path(base: str) -> str:
    p = Path(base)
    if not p.exists():
        return base
    stem = p.stem
    ext  = p.suffix
    ts   = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    return str(p.parent / f"{stem}_{ts}{ext}")


output_file = resolve_output_path(BASE_OUTPUT)
print(f"📁 Archivo de salida: {output_file}")

try:
    with open(BASE_OUTPUT, "r", encoding="utf-8") as f:
        accepted_list = json.load(f)
except FileNotFoundError:
    accepted_list = []

accepted_map = {
    a["name"]: {
        "main": a.get("image_url", ""),
        "others": a.get("other_image_url", [])
    }
    for a in accepted_list
}


# ── UTILIDADES ─────────────────────────────────────

def load_image_from_bytes(raw: bytes, max_size=(420, 420)):
    try:
        img = Image.open(BytesIO(raw)).convert("RGB")
        img.thumbnail(max_size, Image.LANCZOS)
        return img
    except:
        return None


def fetch_url(url: str, timeout=8):
    try:
        resp = requests.get(url, timeout=timeout, headers={
            "User-Agent": "Mozilla/5.0"
        })
        resp.raise_for_status()
        return resp.content
    except:
        return None


def search_images(query: str):
    print(f"🔍 {query}")
    query_enc = urllib.parse.quote(query)
    url = f"https://www.bing.com/images/search?q={query_enc}"
    raw = fetch_url(url)
    if not raw:
        return []

    soup = BeautifulSoup(raw.decode("utf-8", errors="ignore"), "lxml")
    urls = []

    for a in soup.find_all("a", class_="iusc"):
        try:
            data = json.loads(a.get("m"))
            urls.append(data["murl"])
        except:
            continue

    return urls[:10]


# ── UI SELECCIÓN ─────────────────────────────────────

class ImageNavigator:

    def select(self, product_name, existing_url=""):

        result = {"event": "skip", "selected": []}
        idx = [0]
        img_urls = []
        selected_urls = []
        cache = {}

        root = tk.Tk()
        root.title("Seleccionar imágenes")

        tk.Label(root, text=product_name, font=("Helvetica", 13, "bold")).pack(pady=8)
        tk.Label(root, text="Selecciona hasta 4 imágenes (1 principal + 3 secundarias)",
                 font=("Helvetica", 9), fg="#666").pack()

        # búsqueda
        frame = tk.Frame(root)
        frame.pack()

        query_var = tk.StringVar(value=product_name)
        entry = tk.Entry(frame, textvariable=query_var, width=40)
        entry.pack(side="left")

        btn_search = tk.Button(frame, text="Buscar")
        btn_search.pack(side="left")

        counter = tk.StringVar()
        tk.Label(root, textvariable=counter).pack()

        img_label = tk.Label(root)
        img_label.pack(pady=10)

        status = tk.StringVar()
        tk.Label(root, textvariable=status).pack()

        # botones
        btn_frame = tk.Frame(root)
        btn_frame.pack()

        btn_prev = tk.Button(btn_frame, text="⬅")
        btn_next = tk.Button(btn_frame, text="➡")
        btn_add = tk.Button(btn_frame, text="➕ Añadir", bg="green", fg="white")
        btn_done = tk.Button(btn_frame, text="✔ Finalizar", bg="blue", fg="white")
        btn_skip = tk.Button(btn_frame, text="⏭ Saltar", bg="red", fg="white")

        btn_prev.grid(row=0, column=0)
        btn_next.grid(row=0, column=1)
        btn_add.grid(row=0, column=2)
        btn_done.grid(row=0, column=3)
        btn_skip.grid(row=0, column=4)

        def show():
            if not img_urls:
                return

            url = img_urls[idx[0]]
            counter.set(f"{idx[0]+1}/{len(img_urls)}")

            if url not in cache:
                raw = fetch_url(url)
                if raw:
                    img = load_image_from_bytes(raw)
                    cache[url] = ImageTk.PhotoImage(img) if img else None
                else:
                    cache[url] = None

            photo = cache[url]
            if photo:
                img_label.config(image=photo)
                img_label.image = photo
            else:
                img_label.config(text="❌")

        def search():
            nonlocal img_urls
            img_urls = []

            query = query_var.get()
            results = search_images(query)

            if existing_url:
                img_urls.append(existing_url)

            img_urls.extend(results)
            idx[0] = 0
            show()

        def add():
            if not img_urls:
                return

            url = img_urls[idx[0]]

            if url in selected_urls:
                status.set("Ya añadida")
                return

            if len(selected_urls) >= 4:
                status.set("Máx 4 imágenes")
                return

            selected_urls.append(url)
            status.set(f"{len(selected_urls)} seleccionadas")

        def done():
            if selected_urls:
                result["event"] = "accept"
                result["selected"] = selected_urls
            root.destroy()

        btn_prev.config(command=lambda: (idx.__setitem__(0, max(0, idx[0]-1)), show()))
        btn_next.config(command=lambda: (idx.__setitem__(0, min(len(img_urls)-1, idx[0]+1)), show()))
        btn_add.config(command=add)
        btn_done.config(command=done)
        btn_skip.config(command=root.destroy)
        btn_search.config(command=search)
        entry.bind("<Return>", lambda e: search())

        search()
        root.mainloop()

        return result["event"], result["selected"]


navigator = ImageNavigator()


# ── LOOP ─────────────────────────────────────

for i, p in enumerate(products):
    name = p.get("name", f"Producto {i}")
    print(f"\n[{i+1}/{len(products)}] {name}")

    existing_url = accepted_map.get(name, {}).get("main") or p.get("image_url", "")

    event, selected = navigator.select(name, existing_url)

    if event == "accept" and selected:
        accepted_map[name] = {
            "main": selected[0],
            "others": selected[1:4]
        }


# ── GUARDADO ─────────────────────────────────────

final = []

for p in products:
    name = p.get("name", "")
    accepted = accepted_map.get(name)

    if accepted:
        image_url = accepted["main"]
        other = accepted["others"]
    else:
        image_url = p.get("image_url", "")
        other = p.get("other_image_url", [])

    final.append({
        **p,
        "image_url": image_url,
        "other_image_url": other
    })

with open(output_file, "w", encoding="utf-8") as f:
    json.dump(final, f, indent=2, ensure_ascii=False)

print(f"\n✅ Guardado en {output_file}")