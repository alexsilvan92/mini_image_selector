# 🎮 Playback — Image Selector v1.0

Herramienta de escritorio para asignar imágenes a los productos del marketplace retro **Playback**. Busca automáticamente en Bing Images y permite revisar, aceptar o saltar cada resultado con una interfaz visual.

---

## Requisitos

- Python 3.10+
- Dependencias:

```bash
pip install -r requirements.txt
```

---

## Uso

1. Coloca `products.json` en la misma carpeta que `main.py`
2. Ejecuta:

```bash
python main.py
```

3. Elige un modo en el diálogo de inicio:

| Modo | Descripción |
|---|---|
| 🔄 Revisar todos | Procesa todos los productos |
| ⚠️ Completar caídas | Solo los que tienen una URL rota |
| ➕ Completar vacías | Solo los que no tienen imagen |

4. Para cada producto se abre una ventana con las imágenes encontradas:
   - Edita el campo de búsqueda y pulsa **🔍 Buscar** (o `Enter`) si el nombre no da buenos resultados
   - Navega con **⬅ / ➡**
   - Pulsa **✅ Aceptar** para guardar o **⏭ Saltar** para pasar al siguiente

---

## Archivos

| Archivo | Descripción |
|---|---|
| `main.py` | Script principal |
| `requirements.txt` | Dependencias |
| `products.json` | Lista de productos (entrada) |
| `accepted.json` | Imágenes aceptadas (salida) |

> Si `accepted.json` ya existe, se crea un nuevo archivo con timestamp (ej. `accepted_2025-06-10_14-32.json`) para no sobreescribir trabajo previo.

---

*Playback Image Selector — v1.0*