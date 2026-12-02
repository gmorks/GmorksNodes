# Registro de cambios — GmorksNodes

> Formato inspirado en [Keep a Changelog](https://keepachangelog.com/es-ES/1.0.0/).
> Para el detalle completo (verificaciones, problemas y resolución por etapa) ver
> [`docs/WORK_LOG.md`](docs/WORK_LOG.md). Para el plan por etapas, ver
> [`docs/REFACTOR_PLAN.md`](docs/REFACTOR_PLAN.md).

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
