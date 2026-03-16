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

accepted_map = {a["name"]: a["image_url"] for a in accepted_list}


# ── Utilidades ──────────────────────────────────────────────────

def load_image_from_bytes(raw: bytes, max_size=(420, 420)) -> Image.Image | None:
    try:
        img = Image.open(BytesIO(raw)).convert("RGB")
        img.thumbnail(max_size, Image.LANCZOS)
        return img
    except Exception:
        return None


def fetch_url(url: str, timeout=8) -> bytes | None:
    try:
        resp = requests.get(url, timeout=timeout, headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"
        })
        resp.raise_for_status()
        return resp.content
    except Exception as e:
        print(f"  ⚠ fetch_url({url[:60]}...): {e}")
        return None


def search_images(query: str) -> list[str]:
    """Busca imágenes en Bing Images."""
    print(f"  🔍 Buscando en Bing: {query!r}")
    query_enc = urllib.parse.quote(query)
    url = f"https://www.bing.com/images/search?q={query_enc}&form=HDRSC2"
    raw = fetch_url(url)
    if not raw:
        return []
    soup = BeautifulSoup(raw.decode("utf-8", errors="ignore"), "lxml")
    urls = []
    for a in soup.find_all("a", class_="iusc"):
        m = a.get("m")
        if m:
            try:
                data = json.loads(m)
                if "murl" in data:
                    urls.append(data["murl"])
            except Exception:
                continue
    return urls[:10]


# ── Diálogo de inicio ───────────────────────────────────────────

def startup_dialog() -> str | None:
    result = {"mode": None}

    root = tk.Tk()
    root.title("Playback — Selector de Imágenes")
    root.resizable(False, False)

    tk.Label(root, text="🎮 Playback Image Selector",
             font=("Helvetica", 15, "bold"), pady=15).pack()
    tk.Label(root, text="¿Qué productos quieres procesar?",
             font=("Helvetica", 11), pady=4).pack()

    frame = tk.Frame(root, pady=10)
    frame.pack(padx=30, pady=5)

    def choose(mode):
        result["mode"] = mode
        root.destroy()

    tk.Button(frame, text="🔄  Revisar todos",
              command=lambda: choose("all"),
              width=32, font=("Helvetica", 11), pady=6).pack(pady=5)

    tk.Button(frame, text="⚠️  Completar caídas  (URL rota)",
              command=lambda: choose("failed"),
              width=32, font=("Helvetica", 11), pady=6).pack(pady=5)

    tk.Button(frame, text="➕  Completar vacías  (sin imagen)",
              command=lambda: choose("empty"),
              width=32, font=("Helvetica", 11), pady=6).pack(pady=5)

    root.protocol("WM_DELETE_WINDOW", root.destroy)
    root.mainloop()
    return result["mode"]


# ── Comprobación de URLs caídas con barra de progreso ───────────

def check_failed_products() -> list[str]:
    root = tk.Tk()
    root.title("Comprobando imágenes...")
    root.resizable(False, False)

    tk.Label(root, text="Comprobando URLs existentes...",
             font=("Helvetica", 12, "bold"), pady=12).pack()

    progress_var = tk.StringVar(value="0 / 0")
    tk.Label(root, textvariable=progress_var, font=("Helvetica", 10)).pack()

    pb = ttk.Progressbar(root, length=320, mode="determinate")
    pb.pack(padx=20, pady=8)

    status_var = tk.StringVar()
    tk.Label(root, textvariable=status_var, font=("Helvetica", 9),
             fg="gray", wraplength=320).pack(pady=4)

    root.update()

    to_check = []
    for p in products:
        name = p.get("name", "")
        url  = accepted_map.get(name) or p.get("image_url", "")
        if url:
            to_check.append({"name": name, "url": url})

    pb["maximum"] = max(len(to_check), 1)
    failed = []

    for i, item in enumerate(to_check):
        progress_var.set(f"{i+1} / {len(to_check)}")
        status_var.set(item["name"])
        pb["value"] = i + 1
        root.update()

        raw = fetch_url(item["url"], timeout=5)
        if not raw or not load_image_from_bytes(raw):
            failed.append(item["name"])
            print(f"  ✗ Rota: {item['name']}")

    root.destroy()
    print(f"\n  → {len(failed)} imágenes rotas encontradas")
    return failed


# ── Navegador de imágenes ───────────────────────────────────────

class ImageNavigator:
    """
    Ventana con campo de búsqueda editable y navegación ⬅ / ➡.
    """

    def select(self, product_name: str, existing_url: str = "") -> tuple[str, str | None]:
        result   = {"event": "skip", "url": None}
        idx      = [0]
        img_urls: list[str] = []
        cache: dict[str, ImageTk.PhotoImage | None] = {}

        root = tk.Tk()
        root.title("Seleccionar imagen")
        root.resizable(False, False)

        # ── Header ──────────────────────────────────────────────
        tk.Label(root, text=f"Producto: {product_name}",
                 font=("Helvetica", 13, "bold"), pady=8).pack()

        # ── Barra de búsqueda ────────────────────────────────────
        search_frame = tk.Frame(root, pady=4)
        search_frame.pack(padx=12, fill="x")

        tk.Label(search_frame, text="Buscar:",
                 font=("Helvetica", 10)).grid(row=0, column=0, padx=(0, 4))

        query_var   = tk.StringVar(value=product_name)
        query_entry = tk.Entry(search_frame, textvariable=query_var,
                               font=("Helvetica", 10), width=42)
        query_entry.grid(row=0, column=1, padx=4)

        btn_search = tk.Button(
            search_frame, text="🔍 Buscar",
            font=("Helvetica", 10), bg="#2196F3", fg="white", padx=6
        )
        btn_search.grid(row=0, column=2, padx=4)

        search_status_var = tk.StringVar()
        tk.Label(search_frame, textvariable=search_status_var,
                 font=("Helvetica", 9), fg="#888").grid(row=0, column=3, padx=6)

        # ── Contador ─────────────────────────────────────────────
        counter_var = tk.StringVar(value="")
        tk.Label(root, textvariable=counter_var,
                 font=("Helvetica", 10), fg="#555").pack()

        # ── Área imagen fija ──────────────────────────────────────
        img_frame = tk.Frame(root, width=460, height=460, bg="#e8e8e8")
        img_frame.pack_propagate(False)
        img_frame.pack(padx=12, pady=6)

        img_label = tk.Label(img_frame, bg="#e8e8e8")
        img_label.place(relx=0.5, rely=0.5, anchor="center")

        status_var = tk.StringVar()
        tk.Label(root, textvariable=status_var,
                 font=("Helvetica", 8), fg="#888", wraplength=460).pack()

        # ── Botones de acción ─────────────────────────────────────
        btn_frame = tk.Frame(root, pady=10)
        btn_frame.pack()

        btn_prev   = tk.Button(btn_frame, text="⬅ Anterior",  width=12, font=("Helvetica", 11))
        btn_accept = tk.Button(btn_frame, text="✅ Aceptar",   width=12, font=("Helvetica", 11),
                               bg="#4CAF50", fg="white")
        btn_next   = tk.Button(btn_frame, text="Siguiente ➡", width=12, font=("Helvetica", 11))
        btn_skip   = tk.Button(btn_frame, text="⏭ Saltar",    width=12, font=("Helvetica", 11),
                               bg="#f44336", fg="white")

        btn_prev.grid(row=0, column=0, padx=4)
        btn_accept.grid(row=0, column=1, padx=4)
        btn_next.grid(row=0, column=2, padx=4)
        btn_skip.grid(row=0, column=3, padx=4)

        # ── Lógica de carga ───────────────────────────────────────
        def load_and_show():
            if not img_urls:
                counter_var.set("Sin resultados")
                img_label.config(image="", text="🔍 Sin imágenes", font=("Helvetica", 14))
                status_var.set("")
                btn_prev.config(state=tk.DISABLED)
                btn_next.config(state=tk.DISABLED)
                btn_accept.config(state=tk.DISABLED)
                return

            btn_accept.config(state=tk.NORMAL)
            i   = idx[0]
            url = img_urls[i]
            counter_var.set(f"Imagen {i+1} / {len(img_urls)}")
            status_var.set("Cargando...")
            img_label.config(image="", text="⏳", font=("Helvetica", 30))
            root.update()

            if url not in cache:
                raw = fetch_url(url)
                if raw:
                    pil = load_image_from_bytes(raw)
                    cache[url] = ImageTk.PhotoImage(pil, master=root) if pil else None
                else:
                    cache[url] = None

            photo = cache[url]
            if photo:
                img_label.config(image=photo, text="")
                img_label.image = photo
                status_var.set(url[:72])
            else:
                img_label.config(image="", text="❌ No se pudo cargar",
                                 font=("Helvetica", 12))
                status_var.set("Error al cargar imagen")

            btn_prev.config(state=tk.NORMAL if i > 0 else tk.DISABLED)
            btn_next.config(state=tk.NORMAL if i < len(img_urls) - 1 else tk.DISABLED)

        def do_search():
            query = query_var.get().strip()
            if not query:
                return

            btn_search.config(state=tk.DISABLED)
            search_status_var.set("Buscando...")
            root.update()

            new_urls = search_images(query)

            img_urls.clear()
            if existing_url:
                img_urls.append(existing_url)
            img_urls.extend(u for u in new_urls if u != existing_url)

            idx[0] = 0
            count  = len(img_urls) - (1 if existing_url else 0)
            search_status_var.set(f"{count} resultado{'s' if count != 1 else ''}")
            btn_search.config(state=tk.NORMAL)
            load_and_show()

        def on_prev():
            if idx[0] > 0:
                idx[0] -= 1
                load_and_show()

        def on_next():
            if idx[0] < len(img_urls) - 1:
                idx[0] += 1
                load_and_show()

        def on_accept():
            result["event"] = "accept"
            result["url"]   = img_urls[idx[0]]
            root.destroy()

        def on_skip():
            root.destroy()

        btn_prev.config(command=on_prev)
        btn_next.config(command=on_next)
        btn_accept.config(command=on_accept)
        btn_skip.config(command=on_skip)
        btn_search.config(command=do_search)
        query_entry.bind("<Return>", lambda _e: do_search())
        root.protocol("WM_DELETE_WINDOW", on_skip)

        do_search()
        root.mainloop()

        return result["event"], result["url"]


navigator = ImageNavigator()


# ── Selección de modo ───────────────────────────────────────────

mode = startup_dialog()

if mode is None:
    print("Cancelado.")
    exit()

if mode == "all":
    to_process = products

elif mode == "empty":
    to_process = [
        p for p in products
        if not p.get("image_url") and not accepted_map.get(p.get("name", ""))
    ]
    print(f"→ {len(to_process)} productos sin imagen")

elif mode == "failed":
    print("Comprobando URLs existentes...")
    failed_names = set(check_failed_products())
    to_process = [p for p in products if p.get("name", "") in failed_names]
    print(f"→ {len(to_process)} productos con imagen rota")


# ── Loop principal ──────────────────────────────────────────────

for i, product in enumerate(to_process):
    name = product.get("name", f"Producto {i}")
    print(f"\n[{i+1}/{len(to_process)}] {name}")

    existing_url = accepted_map.get(name) or product.get("image_url", "")

    event, selected_url = navigator.select(name, existing_url)

    if event == "accept" and selected_url:
        accepted_map[name] = selected_url
        print(f"  ✔ Aceptada: {selected_url[:60]}")
    else:
        print("  ⏭ Saltado")


# ── Guardar ─────────────────────────────────────────────────────

final = []
for p in products:
    name  = p.get("name", "")
    url   = accepted_map.get(name) or p.get("image_url", "")
    entry = {**p, "image_url": url}
    final.append(entry)

with open(output_file, "w", encoding="utf-8") as f:
    json.dump(final, f, indent=2, ensure_ascii=False)

updated = sum(1 for p in final if p.get("image_url"))
missing = sum(1 for p in final if not p.get("image_url"))
print(f"\n✅ Guardado en: {output_file}")
print(f"   • {updated} productos con imagen")
print(f"   • {missing} productos sin imagen")