# GmorksNodes

Suite unificada de nodos personalizados y widgets de JavaScript para **ComfyUI**.
Reúne en un solo paquete seis herramientas que antes vivían en proyectos separados,
compartiendo categoría de menú, iconos y una única carpeta `web/`.

> **Uso personal.** Esta suite no está pensada para publicarse en un repositorio público.
> Los nodos ya están probados y operativos; cualquier cambio debe preservar su funcionamiento.

---

## Contenido

| Nodo / extensión | ID de nodo | API | Categoría del menú |
|---|---|---|---|
| 🎭 Character LoRA (3 slots) | `CharacterLoraSlot` | V1 | `Gmorks/Characters` |
| 📚 Character Library | `GmorksCharacterLibrary` | V3 | `Gmorks/Characters` |
| 🖼️ Character Refs | `GmorksCharacterRefs` | V3 | `Gmorks/Characters` |
| 🔄 Smart List Cycler (WP) | `WPSmartListCycler` | V1 | `Gmorks/Logic` |
| 👁️ Watch Point | `WatchPoint` | V1 | `Gmorks/Watchpoint` |
| 📤 Preview Image (Discord) | `PreviewImageWithDiscord` | V1 | `Gmorks/Image` |
| 🧹 Prompt Cleaner | — | Extensión JS | — (solo ajustes/atajo) |

Todos los nodos aparecen bajo el menú **Gmorks/** con icono en el nombre.

---

## Estructura del proyecto

```
GmorksNodes/
├── __init__.py                  # Punto de entrada: registra nodos (V1+V3), web y rutas del editor
├── requirements.txt             # Dependencias (Pillow, requests, numpy)
├── pyproject.toml               # Metadatos del proyecto y configuración de herramientas
├── README.md                    # Este archivo
├── docs/                        # Documentación de trabajo (análisis y plan de refactorización)
│
├── character_lora/              # 🎭 Character LoRA
│   ├── character_lora_loader.py #    Nodo V1 + caché de LoRAs
│   └── __init__.py
│
├── character_library/           # 📚 Character Library + 🖼️ Character Refs
│   ├── nodes.py                 #    Nodos V3 (io.ComfyNode)
│   ├── character_logic.py       #    Lógica de prompt, outfit, accesorio y referencias
│   ├── library_store.py         #    Almacenamiento en disco (carpetas por personaje)
│   ├── editor_api.py            #    Leer/guardar con revisión, validación y respaldo
│   ├── editor_characters.py     #    Crear, duplicar, papelera y "copiar a todos"
│   ├── editor_refs.py           #    Imágenes de referencia (listar, subir, renombrar, borrar)
│   ├── editor_backup.py         #    Respaldo y restauración en zip
│   ├── editor_routes.py         #    Rutas HTTP bajo /gmorks/character_library/*
│   ├── migrate_csv.py           #    Script: importar personajes desde un CSV
│   ├── check_against_csv.py     #    Script: prueba de aceptación contra el CSV
│   └── __init__.py
│
├── wp_list/                     # 🔄 Smart List Cycler
│   ├── list_cycler.py           #    Nodo V1 + ruta /gmorks/wp/list_cycler/reset
│   └── __init__.py
│
├── watchpoint/                  # 👁️ Watch Point
│   ├── logger.py                #    Logging estructurado (WatchPointLogger)
│   ├── settings.py              #    Ajustes persistentes (SettingsManager)
│   ├── dialogs.py                #    Diálogo de ajustes (⚙)
│   ├── windows.py               #    Gestor de ventanas + ventana flotante (Tkinter)
│   ├── node.py                  #    Nodo V1 WatchPoint + registro y limpieza global
│   ├── preview_monitor_icon.png #    Icono de la ventana
│   ├── watchpoint_settings.json #    Ajustes persistentes de la ventana
│   └── __init__.py
│
├── discord/                     # 📤 Preview Image (Discord)
│   ├── send_to_discord.py       #    Nodo V1 que previsualiza y envía a Discord
│   ├── webhook.py                #    Lógica de envío/compresión/lote (DiscordSender)
│   ├── config.ini               #    Webhook y ajustes del envío
│   └── __init__.py
│
├── data/                        # Estado persistente (list_state.json del ciclador)
│
└── web/                         # Todo el JavaScript que ComfyUI sirve (WEB_DIRECTORY)
    ├── character_library_editor.js  # Botón "Edit character" en el nodo
    ├── editor_dialog.js             # Diálogo del editor de personajes
    ├── prompt_cleaner.js            # Limpiador de prompts (atajo y ajustes)
    ├── watchpoint-floating.js       # Ventana de previsualización flotante
    └── wp_list_buttons.js           # Botón "RESET STATE" del ciclador
```

### Cómo carga ComfyUI la suite

ComfyUI importa `__init__.py` del paquete y lee `NODE_CLASS_MAPPINGS`,
`NODE_DISPLAY_NAME_MAPPINGS` y `WEB_DIRECTORY`.

Los nodos V3 (Character Library y Character Refs) se registran **dentro del mismo
diccionario** `NODE_CLASS_MAPPINGS`, usando su `node_id` como clave. Esto es
deliberado: ComfyUI usa un `if/elif` (`if NODE_CLASS_MAPPINGS ... elif comfy_entrypoint`),
por lo que si existiera `NODE_CLASS_MAPPINGS` los nodos declarados por
`comfy_entrypoint` se **ignorarían**. Registrar todo por diccionario garantiza que
las dos APIs convivan con una sola vía de carga.

---

## Requisitos

- **ComfyUI** (soporta API V1 y V3).
- **Python 3.10 o superior**.
- **Tkinter** (incluido con Python en Windows) para la ventana flotante de Watch Point.
- Dependencias de Python (normalmente ya venían con ComfyUI):

  ```
  Pillow>=11.0.0
  requests>=2.32.0
  numpy>=1.26.0
  ```

- Un **webhook de Discord** si vas a usar el envío a Discord (opcional).

---

## Instalación

1. Copia la carpeta `GmorksNodes/` dentro de `ComfyUI/custom_nodes/`.
2. (Opcional) Instala las dependencias:

   ```powershell
   pip install -r requirements.txt
   ```

3. Reinicia ComfyUI.

Al arrancar, la consola muestra la ubicación de la biblioteca de personajes:

```
[GmorksNodes] Character Library: <ruta> (N personajes)
```

---

## Guía de uso inicial

### 📚 Character Library

Lee una carpeta por personaje y arma el prompt, el outfit, los accesorios y la imagen
de referencia. La biblioteca vive por defecto en `ComfyUI/user/character_library/`
(puedes cambiarla con la variable de entorno `CHARACTER_LIBRARY_PATH`).

- **Entradas:** `character` (dropdown), `outfit`, `accessory`, `reference`,
  `character_index` (para ciclar por posición), `face_extra`, `outfit_override`.
- **Salidas:** `name`, `trigger`, `face_block`, `hair_block`, `body`, `outfit`,
  `outfit_upper`, `outfit_lower`, `accessories`, `character_prompt`, `negative`,
  `reference` (IMAGE), `reference_name`.
- En el nodo aparece el botón **"Edit character"** que abre el editor visual
  (crear, duplicar, editar, subir referencias, respaldar y restaurar).

Cada personaje es una carpeta con:

```
personaje/
├── character.json    # datos (config_version, name, trigger, face, outfits...)
└── refs/             # imágenes de referencia (face.png, body.png, uniform.png...)
```

### 🖼️ Character Refs

Saca las tres referencias de identidad del personaje (`face`, `body`, `uniform`) como
imágenes. Conecta la salida `name` de Character Library en su entrada `name` para que
los dos nodos apunten siempre al mismo personaje. Si falta una referencia, esa salida
sale con una imagen negra y se avisa por consola.

### 🎭 Character LoRA (3 slots)

Aplica hasta 3 LoRAs a `model` y `clip` cuando la entrada `name` coincide con
`character`; si no coinciden, deja pasar todo sin cambios. Se puede encadenar entre
sí usando `lora_stack`.

### 🔄 Smart List Cycler (WP)

Recorre una lista de valores en cada ejecución. Modos: `increment-wrap`,
`random-shuffled` y `fixed`. El estado se guarda en `data/list_state.json`.
El botón **"RESET STATE"** del nodo limpia el estado (ruta `POST /gmorks/wp/list_cycler/reset`).

### 👁️ Watch Point

Previsualiza imágenes en una ventana flotante (Tkinter) además del monitor.
Ajustes persistentes en `watchpoint/watchpoint_settings.json`.

### 📤 Preview Image (Discord)

Previsualiza la imagen y, opcionalmente, la envía a un webhook de Discord.
Configura el webhook en `discord/config.ini`. Con `batch_mode` acumula varias
imágenes antes de enviarlas.

### 🧹 Prompt Cleaner

Extensión de JavaScript (sin nodos). Agrega ajustes y un atajo de teclado
(**Ctrl+Shift+B**) para limpiar el prompt del campo activo.

---

## Scripts de la biblioteca de personajes

Desde `character_library/`:

```powershell
# Importar personajes desde un CSV (no sobrescribe carpetas existentes)
python migrate_csv.py --csv "C:\ruta\dablc_characters_v6.csv" --dry-run

# Prueba de aceptación: compara el prompt del nodo contra la cadena reconstruida del CSV
python check_against_csv.py --csv "C:\ruta\dablc_characters_v6.csv"
```

---

## Desarrollo

- Herramienta de pruebas: **pytest** (configurada en `pyproject.toml`).
- Las pruebas viven **fuera del paquete**, en `../tests/` (junto al workspace), porque
  `__init__.py` importa módulos de ComfyUI y pytest no puede importar el paquete fuera
  de ComfyUI. Ejecutar desde la carpeta `GmorksNodes/`:

  ```powershell
  pytest
  ```

- Notas de trabajo y hoja de ruta de refactorización en [`docs/`](docs/):
  - [`docs/ANALYSIS.md`](docs/ANALYSIS.md) — análisis del codebase por componente.
  - [`docs/REFACTOR_PLAN.md`](docs/REFACTOR_PLAN.md) — plan de unificación arquitectónica.

---

## Notas

- Esta suite es de **uso personal**; el `pyproject.toml` incluye metadatos mínimos y
  no está preparada para publicación.
- Si editas la biblioteca de personajes a mano, refresca los nodos con la tecla **R**
  para que los dropdowns se actualicen.
