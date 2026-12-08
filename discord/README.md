# discord

## Propósito y alcance

Subpaquete que implementa el nodo **PreviewImageWithDiscord** (API V1): genera previsualizaciones PNG de imágenes ComfyUI y opcionalmente las envía a un webhook de Discord. Soporta envío individual y por lote con compresión automática a WebP, respaldo ante fallos y guardado del workflow JSON. Toda la lógica de red y transporte está aislada en `DiscordSender`.

## Relaciones con core/ y otros módulos

| Qué se importa | De dónde | Uso |
|---|---|---|
| `logging` (alias `log`) | `..core.logging` (`core/logging.py`) | `log.info()`, `log.warning()`, `log.error()`, `log.debug()` en todo el módulo. |
| `paths` (alias `core_paths`) | `..core.paths` (`core/paths.py`) | `core_paths.resource(__file__, 'config.ini')` para resolver la ruta de configuración local. |

**No hay relación** con `core/atomic_io.py`, `watchpoint/`, `character_library/`, `character_lora/`, `wp_list/` ni con `web/`.

Dependencias externas: `requests` (envíos HTTP al webhook), `PIL`/`Pillow` (manipulación y compresión de imágenes), `numpy`, `folder_paths` y `configparser` (ComfyUI / stdlib).

## Puntos de entrada (nodos, rutas o funciones clave)

- **Nodo**: `PreviewImageWithDiscord` en `send_to_discord.py`.
  - Categoría: `Gmorks/Image`. `OUTPUT_NODE = True`.
  - Entradas obligatorias: `images` (IMAGE), `send_to_discord` (BOOLEAN, default False), `batch_mode` (BOOLEAN, default False). Opcional: `passthrough_image` (IMAGE). Ocultos: `prompt`, `extra_pnginfo`.
  - Salidas: `image` (IMAGE). Devuelve diccionario `{"ui": {...}, "result": (...)}`.
  - Método principal: `preview_images()`.
  - Guarda el workflow JSON en `temp/workflow_log.json` si está disponible.

- **Clase interna**: `DiscordSender` en `webhook.py` (sin dependencia de ComfyUI).
  - Constructor: recibe `webhook_url`, `batch_size`, `enable_fallback`, `enable_compression`, `compression_quality`, `max_file_size_mb`.
  - Métodos públicos: `enqueue()` (acumula para lote), `flush()` (envía pendientes), `send_single()` (envío inmediato con compresión opcional).
  - Métodos internos: `_attempt_send_batch()`, `_attempt_send_single()`, `_attempt_send_single_for_batch()`, `compress_image()`, `_cleanup_temp_files()`.

- **Registro**: `__init__.py` reexporta `NODE_CLASS_MAPPINGS` y `NODE_DISPLAY_NAME_MAPPINGS` desde `send_to_discord.py`.

- **Rutas HTTP**: ninguna. No se registran endpoints web.

## Datos, límites y configuración

- **Archivo de configuración**: `discord/config.ini` (plantilla en `discord/config.example`). Sección `[Discord]` con `webhook_url`; sección `[Fallback]` con `enable_fallback`, `enable_compression`, `compression_quality`, `max_file_size_mb`.
- **Límites de Discord**: 25 MB total por mensaje (lote). Si se supera, se activa el respaldo individual.
- **Compresión**: WebP con `compression_quality` (1–100, default 80). Se aplica solo si el archivo supera `max_file_size_mb` (default 8 MB). La compresión elimina los metadatos PNG del workflow.
- **Timeouts**: 30 s para envíos individuales, 60 s para envíos por lote.
- **Persistencia**: ninguna. El workflow JSON se escribe como log temporal en la carpeta de salida (`workflow_log.json`), sin acumulación.

## Cuándo abrir el código fuente

- Para cambiar la lógica de envío (compresión, fallback, timeouts) → `webhook.py`.
- Para modificar las entradas/salidas del nodo o el flujo de previsualización → `send_to_discord.py`, `INPUT_TYPES()` y `preview_images()`.
- Para ajustar la configuración (nuevos parámetros, nuevas secciones) → `config.example` y `send_to_discord.py`, `__init__()` y `load_config()`.
- Para depurar envíos fallidos → `webhook.py`, métodos `_attempt_send_*()` y el manejo de `log.error()`.