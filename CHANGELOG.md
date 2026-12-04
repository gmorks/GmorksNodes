# Registro de cambios — GmorksNodes

> Formato inspirado en [Keep a Changelog](https://keepachangelog.com/es-ES/1.0.0/).
> Para el detalle completo (verificaciones, problemas y resolución por etapa) ver
> [`docs/WORK_LOG.md`](docs/WORK_LOG.md). Para el plan por etapas, ver
> [`docs/REFACTOR_PLAN.md`](docs/REFACTOR_PLAN.md).

## [Unreleased]

### Added

- Botón **Open viewer** en el nodo Watch Point (`web/watchpoint_open_viewer.js`): abre el
  visor web en otra pestaña, o lo trae al frente si ya está abierto. Usa la dirección base
  de ComfyUI (no una fija), por lo que sigue funcionando con otro puerto, host o ruta. Es
  solo de interfaz: no se guarda en el workflow (`serialize: false`, igual que
  "Edit character" y "RESET STATE"), así que no cambia las entradas del nodo ni los valores
  guardados de `floating_preview` y `monitor_preview`.

## [1.1.0] — 2026-12-02

Rework de **Watch Point**: la ventana de escritorio (Tkinter) se reemplaza por un visor
web con historial y envío a Discord. Detalle completo, decisiones y verificaciones en
[`docs/WATCHPOINT_WEB_WORK_LOG.md`](docs/WATCHPOINT_WEB_WORK_LOG.md).

### Added

- **Visor web de Watch Point** en `/gmorks/watchpoint/` (`watchpoint/web_bridge.py`,
  `watchpoint/viewer/index.html`): zoom, mover, ajustar, 1:1, pantalla completa, panel de
  texto (`opt_signal_text`), estado de conexión y reconexión automática. Corre dentro del
  proceso de ComfyUI; cerrar la pestaña no afecta al workflow.
- **Historial por sesión** (`watchpoint/history.py`): todas las imágenes de cada lote se
  guardan en `data/watchpoint_history/` con el workflow incrustado en el PNG (respeta
  `--disable-metadata`). Se borra al arrancar ComfyUI y tiene un tope de seguridad
  (300 imágenes / 3 GB). Franja de miniaturas con selección múltiple, borrado,
  navegación con ← / →, "Más reciente" y minimizar.
- **Envío manual a Discord desde el historial** (`watchpoint/discord_send.py`): usa el
  `discord/config.ini` existente; el webhook nunca llega al navegador. Si la imagen
  supera `max_file_size_mb` baja un escalón (PNG → WebP + `workflow.json` → WebP reducido
  + `workflow.json` → solo `workflow.json`), de modo que el workflow nunca se pierde.
  Reintentos ante errores de red, 5xx y límite de frecuencia (429); marcas ✓ / ! por imagen.
- Entradas ocultas del nodo `WatchPoint`: `unique_id`, `prompt` y `extra_pnginfo`
  (ComfyUI las rellena solo; no cambian las entradas visibles).
- `docs/WATCHPOINT_WEB_*.md` y `docs/WatchPoint_Web_Spec.md`: especificación, análisis,
  plan y bitácora del rework.

### Changed

- **`monitor_preview`** ahora alimenta el visor web y el historial en lugar de abrir una
  ventana de Tkinter. `floating_preview` (widget JS dentro del grafo) no cambia; recibe una
  copia del PNG en la carpeta temporal de ComfyUI.
- `WatchPoint.watch()` es tolerante a fallos: si no se puede guardar una imagen, se anota
  en el log, se avisa en el visor y el workflow continúa sin alterar la imagen que pasa.
- Los mensajes de error del envío a Discord se limpian para no mostrar nunca la URL
  (ni el token) del webhook en el visor ni en los logs de Watch Point.
- README: guía de Watch Point, estructura del proyecto, requisitos y configuración de
  Discord actualizados.
- `pyproject.toml`: versión `1.0.0` → `1.1.0`. El empaquetado incluye ahora
  `viewer/*.html` y `*.example`, y **deja de incluir `*.ini`** para que `discord/config.ini`
  (con el webhook) nunca viaje dentro de un paquete construido; solo `config.example`.
- `requirements.txt`: sin paquetes nuevos (se documenta que `aiohttp` y `psutil` vienen
  con ComfyUI).

### Removed

- Ventana de Tkinter de Watch Point: `watchpoint/windows.py`, `watchpoint/dialogs.py`,
  `watchpoint/settings.py` y `watchpoint/watchpoint_settings.json`. Tkinter ya no es un
  requisito, y `screeninfo` / `pywin32` (opcionales, nunca estuvieron en
  `requirements.txt`) dejan de usarse.
- Funciones de la ventana sin equivalente directo en el visor: selector de monitor y
  fullscreen multi-monitor (ahora se arrastra la pestaña al monitor deseado), tamaños de
  ventana fijos / mitad / cuarto, inicio en pantalla completa, cierre protegido, y los
  botones de **guardar como PNG/JPEG** (con calidad configurable) y **copiar al
  portapapeles**. Mientras tanto, el clic derecho del navegador sobre la imagen ofrece
  "Guardar imagen como…" y "Copiar imagen" (PNG con workflow; sin opción JPEG).

### Notes

- **Verificación:** W1 a W4 se verificaron con carga real en ComfyUI (el envío a Discord,
  con un webhook real). El retiro de Tkinter (W5) se revisó en el repo y se confirmó junto
  con W4, ya sin los archivos de la ventana.
- **Intocables, sin cambios:** `node_id = "WatchPoint"`, el nombre visible `👁️ Watch Point`
  y las entradas visibles del nodo (`images`, `floating_preview`, `monitor_preview`,
  `opt_signal_text`); los workflows guardados siguen cargando.
- `docs/WATCHPOINT_WEB_*.md` se conservan como historial del rework.
- Límite de archivos de los **webhooks** de Discord: no se pudo confirmar con documentación
  oficial; depende del servidor (8 MB base según fuentes de terceros) y no sigue el límite
  de las cuentas de usuario. El envío usa el `max_file_size_mb` configurado y aprende de
  las respuestas 413.
- Conocido (preexistente, `discord/webhook.py`): ante un fallo de red, `requests` incluye la
  URL del webhook en el mensaje y el nodo Preview Image (Discord) lo imprime en la consola
  local. No compartir esos logs.

## [1.0.0] — 2026-12-01

Cierre del plan de unificación E0–E6: los 6 proyectos de nodos quedan integrados en un
solo paquete (`GmorksNodes`), con utilidades compartidas, idioma/estilo homogéneos,
módulos grandes divididos y una convención única de nombres (extensiones JS y rutas
HTTP bajo el prefijo `Gmorks`). Suite de uso personal; todas las etapas fueron
verificadas con carga real en ComfyUI.

### Added

- `core/`: utilidades compartidas de toda la suite (`logging`, `paths`, `atomic_io`).
- `character_library/constants.py`: límites compartidos del editor de personajes,
  antes dispersos por varios módulos.
- `watchpoint/logger.py`, `watchpoint/settings.py`, `watchpoint/dialogs.py`,
  `watchpoint/windows.py`, `watchpoint/node.py`: división de `watch_point.py`
  (1289 líneas) por responsabilidad, conservando la superficie pública
  (`NODE_CLASS_MAPPINGS`, `NODE_DISPLAY_NAME_MAPPINGS`, `cleanup_all_watchpoints`).
- `discord/webhook.py`: clase `DiscordSender` con la lógica de envío por webhook
  (cola de lote, compresión a WebP, respaldo individual, limpieza de temporales),
  separada del nodo `PreviewImageWithDiscord`.
- `docs/ANALYSIS.md`, `docs/REFACTOR_PLAN.md`, `docs/WORK_LOG.md`: documentación del
  análisis, el plan por etapas y la bitácora detallada de ejecución.
- `../tests/`: suite de pruebas (`pytest`) para la lógica de Character Library y las
  rutas HTTP del editor, vivida fuera del paquete a propósito.

### Changed

- **Rutas HTTP** bajo el prefijo único `/gmorks/*`:
  - `/character_library/*` → `/gmorks/character_library/*` (13 rutas del editor).
  - `/wp/list_cycler/reset` → `/gmorks/wp/list_cycler/reset`.
- **Nombres de extensión JS** bajo el prefijo único `Gmorks.*`:
  - `WatchPoint.FloatingPreview` → `Gmorks.WatchPoint.FloatingPreview`.
  - `WatchPoint.ListCyclerButtons` → `Gmorks.WPSmartListCycler.Buttons`.
  - `PromptCleaner` → `Gmorks.PromptCleaner`.
- **Idioma y estilo**: `send_to_discord.py` y `watchpoint-floating.js` traducidos al
  español (docstrings, comentarios, logs); indentación unificada (Python 4 / JS 2
  espacios) en toda la suite.
- Todos los `print(...)` de runtime migrados al log unificado `[GmorksNodes]`
  (`core.logging`), con nivel de depuración controlado por la variable de entorno
  `GMORKS_DEBUG`.
- Rutas a recursos (`config.ini`, `watchpoint_settings.json`, el icono de Watch Point,
  `list_state.json`) resueltas con `core.paths` en lugar de rutas relativas sueltas.
- `character_library/`: reintegrada sobre la versión más reciente del editor (v0.6.0),
  adaptada a `core/` y `constants.py` de la suite.
- `pyproject.toml`: incluye `core*` en el empaquetado; versión `0.1.0` → `1.0.0`.
- `CharacterRefsNode` (`character_library/nodes.py`): el `display_name` del esquema V3
  pasó de `"Character Refs"` a `"🖼️ Character Refs"` para que el menú muestre el mismo
  ícono que el resto de los nodos.

### Fixed

- **Bug de carga de nodos V3**: ComfyUI usa `NODE_CLASS_MAPPINGS` con prioridad sobre
  `comfy_entrypoint` (es un `if/elif`, no ambos). Los nodos V3 de Character Library
  ahora se registran en el mismo diccionario unificado que los nodos V1, junto con el
  resto de la suite.
- `web/wp_list_buttons.js`: `DEBUG` sin declarar anulaba el feedback visual (parpadeo
  verde) del botón RESET; corregido y con manejo de errores de red por consola.
- `wp_list/list_cycler.py`: `DEBUG = True` fijo en el código; ahora depende de
  `GMORKS_DEBUG` (apagado por defecto). El log de error de guardado quedó siempre
  visible (no es un log de depuración).
- `web/watchpoint-floating.js`: 18 `console.log` de depuración silenciados por defecto
  (activables con `localStorage['gmorks-debug'] = '1'`); se conservaron los avisos y
  errores reales.
- `character_library/editor_routes.py`: `NameError` latente en `_read_json` y
  `restore_backup` tras centralizar los límites en `constants.py` (quedaron usos sin
  prefijo de `MAX_JSON_BODY`/`MAX_RESTORE_BODY`).

### Removed

- `watchpoint/watch_point.py` (1289 líneas): eliminado tras dividirlo en los módulos
  nuevos de `watchpoint/` y verificar que no quedaban referencias externas.

### Notes

- Suite de **uso personal**; no se publica en el registro de ComfyUI
  (`pyproject.toml` marca `"Private :: Do Not Upload"`).
- **Intocables, sin cambios en esta ni en ninguna etapa:** `node_id`, claves de
  `NODE_CLASS_MAPPINGS`, nombres visibles de nodo y la estrategia de registro V1+V3
  por diccionario único.
- 2 pruebas de `tests/test_editor_backup.py` fallan por una dependencia implícita de
  semántica POSIX (separador `/`) en el propio test al correr en Windows; no son una
  regresión de la suite (ver `docs/WORK_LOG.md`, Etapa 5).
