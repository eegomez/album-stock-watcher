# ML Stock Watcher

Revisa una página de producto de MercadoLibre cada ~40 segundos y, cuando aparece stock, abre el navegador en la página y hace sonar una alarma con voz hasta que apretás OK.

Funciona en **Windows** y **macOS**.

## 1. Instalar Python

Bajalo de https://www.python.org/downloads/ e instalalo.

> ⚠️ **En Windows, durante la instalación, tildá la casilla "Add Python to PATH"** (sale en la primera pantalla del instalador). Si no la tildás, los comandos de abajo no van a funcionar.

## 2. Abrir una terminal en esta carpeta

- **Windows**: en el Explorador de archivos, entrá a la carpeta `ml-stock-watcher`, hacé clic derecho sobre un espacio vacío y elegí **"Abrir en Terminal"** (o "Open in Terminal" / "Abrir ventana de PowerShell aquí").
- **macOS**: abrí la app **Terminal**, escribí `cd ` (con el espacio al final) y arrastrá la carpeta `ml-stock-watcher` a la ventana de la terminal. Apretá Enter.

## 3. Instalar lo que necesita el script

Copiá y pegá los comandos uno por uno en la terminal. Apretá Enter después de cada uno y esperá a que termine.

**Windows (PowerShell):**

```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
playwright install chromium
```

**macOS:**

```
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
playwright install chromium
```

Esto se hace **una sola vez**.

## 4. Correr el script

En la misma terminal (donde ya activaste `.venv`):

```
python watcher.py
```

Dejá la terminal abierta. Cuando aparezca stock, vas a ver/escuchar la alarma y se va a abrir el navegador. Para parar, apretá **Ctrl+C**.

### La próxima vez que quieras correrlo

Abrí terminal en la carpeta y pegá:

**Windows:** `.venv\Scripts\activate` y después `python watcher.py`

**macOS:** `source .venv/bin/activate` y después `python watcher.py`

## Cambiar de producto

Abrí `watcher.py` con cualquier editor de texto y reemplazá el link de la línea que empieza con `URL =` (arriba de todo) por el link del producto que quieras monitorear.
