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
├── docs/                        # Documentación de trabajo (refactor de la suite y rework web de Watch Point)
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
│   ├── node.py                  #    Nodo V1 WatchPoint + registro y limpieza global
│   ├── web_bridge.py            #    Rutas HTTP y WebSocket del visor (/gmorks/watchpoint/*)
│   ├── history.py               #    Historial de imágenes por sesión (data/watchpoint_history/)
│   ├── discord_send.py          #    Envío manual del historial a Discord (con respaldo del workflow)
│   ├── logger.py                #    Logging estructurado (WatchPointLogger)
│   ├── viewer/
│   │   └── index.html           #    Página del visor (HTML, CSS y JS en un solo archivo)
│   ├── preview_monitor_icon.png #    Icono (sin uso por ahora)
│   └── __init__.py
│
├── discord/                     # 📤 Preview Image (Discord)
│   ├── send_to_discord.py       #    Nodo V1 que previsualiza y envía a Discord
│   ├── webhook.py                #    Lógica de envío/compresión/lote (DiscordSender)
│   ├── config.example           #    Plantilla de configuración (cópiala como config.ini)
│   ├── config.ini               #    Webhook y ajustes del envío (local; NO se sube a git)
│   └── __init__.py
│
├── data/                        # Estado local (no se sube a git): list_state.json del ciclador
│                                #   y watchpoint_history/ (historial de Watch Point, por sesión)
│
└── web/                         # Todo el JavaScript que ComfyUI sirve (WEB_DIRECTORY)
    ├── character_library_editor.js  # Botón "Edit character" en el nodo
    ├── editor_dialog.js             # Diálogo del editor de personajes
    ├── prompt_cleaner.js            # Limpiador de prompts (atajo y ajustes)
    ├── watchpoint-floating.js       # Previsualización flotante dentro del grafo (floating_preview)
    ├── watchpoint_open_viewer.js    # Botón "Open viewer" del nodo Watch Point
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
- Dependencias de Python (normalmente ya venían con ComfyUI):

  ```
  Pillow>=11.0.0
  requests>=2.32.0
  numpy>=1.26.0
  ```

- Un **navegador** para el visor de Watch Point (cualquiera moderno; se abre como una pestaña aparte).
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

Deja ver una imagen **a mitad de un workflow**, sin detenerlo, y guarda un historial de
lo que fue pasando. Se conecta a cualquier salida `IMAGE` y devuelve la misma imagen,
así que puedes dejarlo en medio de la cadena.

- **Entradas:** `images`, `floating_preview`, `monitor_preview`, `opt_signal_text` (texto
  opcional que se muestra en un panel lateral, por ejemplo el prompt).
- **`monitor_preview`** envía las imágenes al **visor web** y al historial.
- **`floating_preview`** es el widget flotante dentro del propio grafo de ComfyUI (no cambió).

**El visor** es una página de tu propio ComfyUI. Lo más fácil es el botón **Open viewer**
del propio nodo: lo abre en otra pestaña (y si ya está abierto, lo trae al frente). Déjalo
abierto y arrástralo al monitor que quieras. También puedes escribir la dirección a mano:

```
http://127.0.0.1:8188/gmorks/watchpoint/        (cambia la dirección si usas otro puerto)
```

- Zoom con la rueda, arrastrar para mover, **Ajustar**, **1:1**, pantalla completa y panel
  de texto. Si se cae la conexión, se reconecta sola.
- **Cerrar la pestaña nunca afecta al workflow**: el nodo solo publica la imagen y sigue.
- **Historial por sesión:** una franja de miniaturas con todas las imágenes (los lotes
  completos, con una insignia `2/4`). Se guarda en `data/watchpoint_history/` y **se borra
  al arrancar ComfyUI** (no se conserva entre reinicios). Dentro de una sesión hay un tope
  de seguridad de 300 imágenes o 3 GB; al pasarse se borran las más viejas (puedes cambiar
  `MAX_ITEMS` y `MAX_BYTES` al inicio de `watchpoint/history.py`).
- **Cada PNG lleva el workflow incrustado**: arrastra una imagen del historial a ComfyUI y
  recupera el workflow completo. Si arrancas ComfyUI con `--disable-metadata`, se guarda sin él.
- **Mensajes en el visor:** si algo falla al guardar una imagen (disco lleno, por ejemplo),
  se avisa en rojo en la barra y el workflow continúa.

| Acción | Cómo |
|---|---|
| Abrir una imagen | Clic en su miniatura |
| Seleccionar varias | Ctrl+clic (una a una) o Shift+clic (rango) · Esc quita la selección |
| Imagen anterior / siguiente | ← / → |
| Mostrar siempre la más reciente | Botón **Más reciente** |
| Borrar | **Borrar selección** (borra también del disco) |
| Minimizar la franja | Botón **Minimizar** (o la tecla H para ocultarla por completo) |
| Ajustar / tamaño real / texto | F / 1 / T |

**Enviar a Discord:** el botón **Enviar a Discord** manda la selección (o la imagen que estás
viendo) usando el mismo `discord/config.ini` del nodo Preview Image (Discord). El webhook
nunca llega al navegador. Cada imagen es un mensaje; se envía en segundo plano y cada
miniatura muestra ✓ o ! con el detalle del resultado. Si una imagen pesa más que
`max_file_size_mb`, se baja un escalón solo y **el workflow nunca se pierde**:

1. PNG original (workflow incrustado).
2. WebP con el `*_workflow.json` adjunto.
3. WebP reducido (75 %, 50 % o 35 %) con el `*_workflow.json` adjunto.
4. Solo el `*_workflow.json`, con un aviso en el mensaje.

Pide confirmación al enviar varias o si alguna ya se envió antes (enviar a un canal no se
puede deshacer).

> **Qué cambió respecto a la antigua ventana:** la ventana de escritorio (Tkinter) ya no
> existe. Para guardar o copiar una imagen usa el clic derecho del navegador sobre la imagen
> ("Guardar imagen como…" / "Copiar imagen"). Ver el CHANGELOG para la lista completa.

### 📤 Preview Image (Discord)

Previsualiza la imagen y, opcionalmente, la envía a un webhook de Discord.
Con `batch_mode` acumula varias imágenes antes de enviarlas.

**Configuración:** copia `discord/config.example` como `discord/config.ini` y pon tu
`webhook_url`. Ese archivo **no se sube a git** (está en `.gitignore`) y lo comparte
Watch Point para su botón **Enviar a Discord**. Si lo editas no hace falta reiniciar
ComfyUI para Watch Point (sí recargar el visor).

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
  - [`docs/WATCHPOINT_WEB_WORK_LOG.md`](docs/WATCHPOINT_WEB_WORK_LOG.md) — bitácora del rework
    de Watch Point (de ventana Tkinter a visor web), con sus decisiones y verificaciones.
    Relacionados: [`WatchPoint_Web_Spec.md`](docs/WatchPoint_Web_Spec.md),
    [`WATCHPOINT_WEB_ANALYSIS.md`](docs/WATCHPOINT_WEB_ANALYSIS.md) y
    [`WATCHPOINT_WEB_REFACTOR_PLAN.md`](docs/WATCHPOINT_WEB_REFACTOR_PLAN.md).

---

## Notas

- Esta suite es de **uso personal**; el `pyproject.toml` incluye metadatos mínimos y
  no está preparada para publicación.
- Si editas la biblioteca de personajes a mano, refresca los nodos con la tecla **R**
  para que los dropdowns se actualicen.
