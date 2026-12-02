# Registro de trabajo — GmorksNodes

> Bitácora de acciones, cambios y tareas pendientes. Mantiene la continuidad y la
> consistencia entre sesiones de trabajo.
>
> Documentos relacionados:
>
> - [`ANALYSIS.md`](ANALYSIS.md) — estado actual del codebase y hallazgos.
> - [`REFACTOR_PLAN.md`](REFACTOR_PLAN.md) — plan de unificación por etapas (E0–E6).

**Convenciones de este registro**

- Una entrada por etapa, con **fecha y hora** de finalización.
- Cada entrada lista: tareas completadas, resultados, problemas y su resolución.
- Las **tareas pendientes** se mantienen en la tabla final, con prioridad y estado.
- Idiomas, estilo y reglas del proyecto: ver `REFACTOR_PLAN.md` §5.

***

## Estado actual (resumen)

| Etapa | Descripción                                    | Estado                         |
| ----- | ---------------------------------------------- | ------------------------------ |
| E0    | Base (README, pyproject, docs, prueba de humo) | **Completada**                 |
| E1    | Correcciones puntuales (DEBUG, logs, fetch)    | **Completada** (carga real OK) |
| E2    | Homogeneización de idioma y estilo             | **Completada** (carga real OK) |
| E3    | Utilidades compartidas y constantes (`core/`)  | **Completada** (carga real OK) |
| E4    | Prefijo único de extensiones JS (`Gmorks.*`)   | **Completada** (carga real OK) |
| E5    | División de módulos grandes                    | **Completada** (carga real OK) |
| E6    | (Opcional) Prefijos de ruta HTTP `Gmorks`      | **Completada** (carga real OK) |

***

## Etapa 0 — Base

**Fecha de finalización:** 2026-11-26

### Tareas completadas

- `README.md`: documentación de la suite, estructura, requisitos, guía por nodo y sección
  "Cómo carga ComfyUI la suite" (explica el comportamiento `if/elif` del cargador).
- `pyproject.toml`: metadatos, dependencias de ejecución, extras de desarrollo (`pytest`),
  `[tool.comfy]` informativo y configuración de `pytest` (`testpaths = ["../tests"]`).
- `docs/ANALYSIS.md`: inventario de archivos, 11 hallazgos transversales (T1–T11),
  análisis por componente, riesgos y priorización.
- `docs/REFACTOR_PLAN.md`: estructura objetivo, convenciones, patrones, prácticas y
  hoja de ruta por etapas (E0–E6) con criterios de aceptación.
- `../tests/test_smoke.py`: prueba de humo de la lógica pura de Character Library.

### Resultados

- TOML válido (`tomllib`), `pytest` en verde, `compileall` sin errores.
- **Ningún archivo de código de nodos fue modificado** en esta etapa.

### Problemas encontrados y resolución

- **Recolección de `pytest` fallida dentro del paquete** (`ModuleNotFoundError:
  No module named 'folder_paths'`): `GmorksNodes/__init__.py` importa módulos de ComfyUI.
  - **Resolución:** mover las pruebas **fuera** del paquete a `../tests/` y fijar
    `testpaths = ["../tests"]`.
- Artefactos temporales de intentos de arranque (`.boot_test*.log`, `__pycache__`, etc.),
  eliminados.

***

## Etapa 1 — Correcciones puntuales

**Fecha de finalización:** 2026-11-25 13:40
**Tipo:** bajo riesgo (no altera la firma de nodos, `node_id` ni rutas HTTP).

### Verificación previa (arranque real de ComfyUI)

- `E:\ComfyUI` arrancó con `python .\main.py` (env `comfy`, Python 3.12.12, ComfyUI 0.39.0).
- Salida relevante, **sin errores ni tracebacks**:
  - `[GmorksNodes] Character Library: E:\ComfyUI\user\character_library (5 personajes)`
  - `[INFO] 0.0 seconds: E:\ComfyUI\custom_nodes\GmorksNodes`
  - `[INFO] Starting server` → `http://127.0.0.1:8188`
- Conclusión: la suite se importa y carga correctamente.

### Tareas completadas

1. **[T4] `DEBUG` sin declarar en `web/wp_list_buttons.js`** (bug latente que anulaba el
   feedback visual del botón RESET).
   - Se retiró el guard `if (DEBUG)` indefinido; el feedback (parpadeo verde) ahora se
     ejecuta siempre tras un reset exitoso.
   - Se añadió `headers: { "Content-Type": "application/json" }` a `api.fetchApi(...)`.
   - Se añadió `.catch(...)` para registrar fallos de red en consola con el prefijo
     `[GmorksNodes]`.
2. **[T5] `DEBUG = True` en `wp_list/list_cycler.py`**.
   - `DEBUG` ahora se deriva de la variable de entorno `GMORKS_DEBUG`
     (`"1"/"true"/"yes"/"on"`), apagada por defecto.
   - Los 3 logs de depuración `WP_Log:` quedan condicionados a `DEBUG`.
   - El log de **error** `WP_Error: Fallo al guardar JSON` se dejó **siempre visible**
     (no es depuración; antes solo se emitía por estar `DEBUG=True`).
3. **[T5] 18 `console.log` de depuración en `web/watchpoint-floating.js`**.
   - Se añadieron un flag `DEBUG` (activable por `localStorage['gmorks-debug'] === '1'`)
     y un helper `log()` que agrupa la salida de depuración.
   - Se reemplazaron los 18 `console.log(...)` por `log(...)` (silenciados por defecto).
   - Se conservaron `console.warn` (1) y `console.error` (2) por ser avisos/errores reales.

### Resultados / verificación

- `py_compile` de `wp_list/list_cycler.py`: **OK**.
- `node --check` (ESM) de `web/wp_list_buttons.js` y `web/watchpoint-floating.js`: **OK**.
- `pytest`: **4 passed**.
- **Verificación en runtime (confirmada por el usuario):** E1 se cargó en ComfyUI real
  **sin problemas**; el botón RESET y la ventana flotante siguen funcionando y **la consola
  queda limpia** (sin logs de depuración).

### Problemas encontrados y resolución

- **Recursión accidental al aplicar el reemplazo masivo:** el `replace_all` de
  `console.log(` → `log(` también afectó al interior del helper `log()`, generando
  `if (DEBUG) log(...args);` (recursión infinita).
  - **Resolución:** se restauró `console.log(...args)` dentro del helper y se verificó con
    `node --check` y un `grep` de control (18 `log(` de llamada + 1 `console.log` interno).

### Archivos modificados en E1

- `web/wp_list_buttons.js`
- `web/watchpoint-floating.js`
- `wp_list/list_cycler.py`

***

## Etapa 2 — Homogeneización de idioma y estilo

**Fecha de finalización:** 2026-11-25 14:54
**Tipo:** bajo riesgo (solo comentarios, docstrings, cadenas de log y espacios; no altera
la firma de nodos, `node_id`, claves de `NODE_CLASS_MAPPINGS` ni rutas HTTP).

### Tareas completadas

1. **[T1/T3] Traducción al español de `discord/send_to_discord.py`** (nodo V1
   `PreviewImageWithDiscord`).
   - Docstrings (`Argumentos:` / `Devuelve:` / `Lanza:`), comentarios, `print(...)` y el
     texto de `last_status` pasaron de inglés a español.
   - Se preservaron literalmente las claves de registro:
     `NODE_CLASS_MAPPINGS = {"PreviewImageWithDiscord": ...}` y
     `NODE_DISPLAY_NAME_MAPPINGS = {"PreviewImageWithDiscord": "📤 Preview Image (Discord)"}`.
2. **[T1/T3] Traducción al español de `web/watchpoint-floating.js`**.
   - Comentarios, mensajes `log` / `console.warn` / `console.error`, textos de UI y el
     bloque de ayuda `showHelp()` pasaron de inglés a español.
   - `name: "WatchPoint.FloatingPreview"` se mantiene tal cual (se renombrará en E4).
3. **\[T3] Unificación de indentación según la convención adoptada (Python 4 / JS 2)**.
   - `send_to_discord.py`: se corrigió un bloque a 13 espacios de indentación
     (en `_cleanup_temp_files`) a los 12 correctos dentro del método.
   - `watchpoint-floating.js`: se reindentó **todo** el archivo de 4 → 2 espacios
     (incluidos los literales de plantilla CSS).

### Resultados / verificación

- `py_compile discord/send_to_discord.py`: **OK**.
- `node --check` (ESM) de `web/watchpoint-floating.js`: **exit 0**.
- `pytest`: **4 passed**.
- Comparación línea a línea contra copias de seguridad (ignorando espacios): **todas las
  diferencias son comentarios / docstrings / cadenas**; la lógica no cambió.
- **Verificación en runtime (confirmada por el usuario):** E2 se cargó en ComfyUI real
  **sin problemas** (P1 y P2).

### Problemas encontrados y resolución

- **Premisa de indentación errónea en la documentación:** tanto `ANALYSIS.md` como
  `REFACTOR_PLAN.md` afirmaban "2 espacios en Python y JS", lo cual era falso.
  - **Resolución:** se midió la indentación real de los 25 archivos `.py`/`.js` con un
    script (`collections.Counter` de anchos de indentación). Resultado: **Python 4 espacios**
    en todos los archivos (las líneas a "2" eran viñetas de docstrings); **JS 2 espacios**,
    salvo `watchpoint-floating.js` (4). Convención definitiva: **Python 4 / JS 2**.
- **Método de medición engañoso (descartado):** una primera versión del script usaba el GCD
  de los anchos, que daba resultados falsos por culpa de literales de plantilla multi-línea
  y de la única línea a 13 espacios. Se sustituyó por un `Counter` de anchos.
- **Correcciones documentales derivadas:**
  - `ANALYSIS.md`: hallazgo **T3** y recomendación **§4.7** reescritos con la convención
    correcta (Python 4 / JS 2).
  - `REFACTOR_PLAN.md`: **§5.1** y criterio de la **Etapa 2** corregidos.

### Archivos modificados en E2

- `discord/send_to_discord.py` (traducido; bloque a 13 → 12 espacios)
- `web/watchpoint-floating.js` (traducido; reindentado 4 → 2 espacios)
- `docs/ANALYSIS.md` (T3 y §4.7)
- `docs/REFACTOR_PLAN.md` (§5.1 y Etapa 2)

### Archivos reindentados/verificados sin cambios de lógica (etapa previa, T3)

- `__init__.py`, `character_lora/character_lora_loader.py`, `web/wp_list_buttons.js`.

***

## Etapa 3 — Utilidades compartidas y constantes

**Fecha de finalización:** 2026-11-25 15:43
**Tipo:** bajo-medio riesgo (nuevos módulos compartidos y migración de usos; **no altera**
firmas de nodos, `node_id`, claves de `NODE_CLASS_MAPPINGS` ni rutas HTTP).

### Tareas completadas

1. **Nuevo subpaquete `core/` (utilidades compartidas de toda la suite, solo stdlib).**
   - `core/__init__.py`: docstring y `__all__ = ["logging", "paths", "atomic_io"]`.
   - `core/logging.py`: log unificado con prefijo único `[GmorksNodes]`; `debug/info/
     warning/error`; el nivel de depuración se activa con la variable de entorno
     `GMORKS_DEBUG` (`1/true/yes/on`), leída una sola vez al importar.
   - `core/paths.py`: resolución de rutas por `__file__` en lugar de repetir
     `os.path.dirname(...)`: `package_root()`, `module_dir()`, `data_dir()`
     (`GmorksNodes/data`) y `resource(module_file, *parts)`.
   - `core/atomic_io.py`: `read_json` (tolerante al BOM, `utf-8-sig`), `write_json_atomic`
     (`os.replace` sobre un temporal), `timestamp()` y `unique_stamped_path(...)`.
2. **Nuevo `character_library/constants.py`** con los límites antes dispersos:
   `TRASH_DIR`, `OLD_DIR`, `MAX_LABEL_LEN`, `MAX_TEXT_LEN`, `MAX_ENTRIES`,
   `MAX_IMAGE_UPLOAD`, `MAX_IMAGE_NAME_LEN`, `THUMB_SIZE`, `BAD_FILENAME_CHARS`,
   `MAX_JSON_SIZE`, `MAX_ZIP_ENTRIES`, `MAX_UNCOMPRESSED_TOTAL`, `MAX_JSON_BODY`,
   `MAX_RESTORE_BODY`.
3. **Migración de usos a `core/`:**
   - `character_library/library_store.py`: `write_json_atomic` desde `core.atomic_io`;
     `print` de `config_version` → `log.warning`.
   - `character_library/editor_characters.py` y `editor_refs.py`: nombres libres
     (`trash_folder`/archivado de refs) vía `unique_stamped_path`; `TRASH_DIR`/`OLD_DIR`
     desde `constants`.
   - `character_library/editor_api.py` y `editor_backup.py`: límites
     (`MAX_TEXT_LEN`/`MAX_LABEL_LEN`/`MAX_ENTRIES`/`MAX_IMAGE_UPLOAD`) desde `constants`.
   - `character_library/editor_routes.py`: `MAX_IMAGE_UPLOAD`, `MAX_JSON_BODY` y
     `MAX_RESTORE_BODY` desde `constants`.
   - `character_library/character_logic.py`: los 3 `print("[CharacterLibrary] ...")`
     → `log.warning`.
   - `wp_list/list_cycler.py`: `core_paths.data_dir()` para `list_state.json`; los 4
     `print`/`WP_Log` → `log.debug`/`log.error` (reescrito en LF).
   - `discord/send_to_discord.py`: `config.ini` vía `core_paths.resource(__file__, ...)`;
     ~20 `print(...)` → `log.info/warning/error/debug`.
   - `watchpoint/watch_point.py`: `watchpoint_settings.json` y el icono vía
     `core_paths.resource(__file__, ...)`; `WatchPointLogger` y los `print` de aviso
     → `log.*`.
   - `character_lora/character_lora_loader.py`: los `print` + el banner de `_fail`
     → `log.*`.
   - `__init__.py`: los 3 `print("[GmorksNodes] ...")` → `log.warning`/`log.info`.
4. **Empaquetado:** `pyproject.toml` incluye `"core*"` en `[tool.setuptools.packages.find]`.

### Patrón de import (importante)

Los módulos que **también** corren como script suelto (`library_store`, `character_logic`,
`editor_characters`, `editor_refs`) importan `core` con **fallback**: primero el relativo
(`from ..core import ...`); si falla, se añade la raíz del paquete a `sys.path` y se usa
`from core import ...`. Los módulos que solo viven dentro del paquete (`__init__`,
`list_cycler`, `send_to_discord`, `watch_point`, `character_lora_loader`) usan el import
relativo directo.

### Resultados / verificación

- `compileall` de `GmorksNodes/`: **OK** (exit 0).
- `pytest`: **4 passed**.
- `check_against_csv.py` (prueba de aceptación, con un CSV sintético de humo):
  **4 de 4 comparaciones idénticas** (exit 0). Confirma que la cadena
  `character_logic → library_store → core.atomic_io/logging` funciona también fuera de
  ComfyUI.
- **Verificación en runtime (confirmada por el usuario):** E3 se cargó en ComfyUI real
  **sin problemas** con todos los cambios y **la consola aparece limpia**.

### Problemas encontrados y resolución

- **`NameError` latente en `editor_routes.py`:** al centralizar los límites en
  `constants.py` se borraron las definiciones locales `MAX_JSON_BODY`/`MAX_RESTORE_BODY`,
  pero quedaron usos sin prefijo en `_read_json` y `restore_backup` (habrían fallado en
  runtime, no en import).
  - **Resolución:** se reemplazaron por `constants.MAX_JSON_BODY` y
    `constants.MAX_RESTORE_BODY`; verificado con `grep` (sin referencias sin prefijo).
- **`edit` fallido en `wp_list/list_cycler.py`** ("String to replace not found"): el
  archivo usaba **CRLF**.
  - **Resolución:** reescritura completa normalizando a **LF** (verificado: 0 CR).
- **`refs.MAX_UPLOAD` inexistente** tras el cambio a `constants`: se corrigió a
  `constants.MAX_IMAGE_UPLOAD` en `editor_routes.py`.

### Archivos creados en E3

- `core/__init__.py`, `core/logging.py`, `core/paths.py`, `core/atomic_io.py`
- `character_library/constants.py`

### Archivos modificados en E3

- `__init__.py`
- `pyproject.toml`
- `character_lora/character_lora_loader.py`
- `character_library/library_store.py`
- `character_library/character_logic.py`
- `character_library/editor_api.py`
- `character_library/editor_backup.py`
- `character_library/editor_characters.py`
- `character_library/editor_refs.py`
- `character_library/editor_routes.py`
- `wp_list/list_cycler.py`
- `discord/send_to_discord.py`
- `watchpoint/watch_point.py`

***

## Etapa 4 — Prefijo único de extensiones JS

**Fecha de finalización:** 2026-11-25 16:03
**Tipo:** bajo riesgo (solo el `name` de las extensiones JS; identificador interno del
frontend; **no** altera `node_id`, `NODE_CLASS_MAPPINGS` ni rutas HTTP).

### Tareas completadas

- Renombrado el `name` de las extensiones JS para que todas compartan el prefijo de la
  suite, según la tabla objetivo de `REFACTOR_PLAN.md` §5:
  | Antes                           | Después                             |
  | ------------------------------- | ----------------------------------- |
  | `WatchPoint.FloatingPreview`    | `Gmorks.WatchPoint.FloatingPreview` |
  | `WatchPoint.ListCyclerButtons`  | `Gmorks.WPSmartListCycler.Buttons`  |
  | `PromptCleaner`                 | `Gmorks.PromptCleaner`              |
  | `Gmorks.CharacterLibraryEditor` | (sin cambios; ya cumplía)           |
- `web/editor_dialog.js` no registra extensión (es un módulo auxiliar): sin cambios.

### Resultados / verificación

- `node --check` (ESM) de `web/wp_list_buttons.js`, `web/watchpoint-floating.js`,
  `web/prompt_cleaner.js` y `web/character_library_editor.js`: **exit 0**.
- `grep` de control: sin referencias a los nombres antiguos en código (solo quedan en la
  documentación y en la tabla de este registro).
- **Verificación en runtime (confirmada por el usuario):** E4 se cargó en ComfyUI real
  **sin problemas**; siguen montando el botón RESET, la ventana flotante/atajos del Watch
  Point y el Prompt Cleaner.

### Archivos modificados en E4

- `web/watchpoint-floating.js`
- `web/wp_list_buttons.js`
- `web/prompt_cleaner.js`

***

## Etapa 5 — División de módulos grandes

**Fecha de finalización:** 2026-11-26
**Tipo:** riesgo medio (división por copia de `watch_point.py` y `send_to_discord.py`;
conserva la superficie pública exacta: `NODE_CLASS_MAPPINGS`, `NODE_DISPLAY_NAME_MAPPINGS`,
`cleanup_all_watchpoints`).

### Tareas completadas

- `watchpoint/watch_point.py` (1289 líneas) dividido en:
  - `logger.py` — `WatchPointLogger` + `wp_logger`.
  - `settings.py` — `SettingsManager`.
  - `dialogs.py` — `WatchPointSettingsDialog`.
  - `windows.py` — `Tooltip`, `WindowManager` + `window_manager`, `WatchPointWindow` y los
    globals de detección (`WIN32_AVAILABLE`, `SCREENINFO_AVAILABLE`, `CTYPES_AVAILABLE`,
    `MONITORINFO`).
  - `node.py` — `ShutdownRegistry` + `shutdown_registry`, nodo `WatchPoint`,
    `NODE_CLASS_MAPPINGS`/`NODE_DISPLAY_NAME_MAPPINGS`, `cleanup_all_watchpoints`.
  - `watchpoint/__init__.py` reexporta desde `.node` (antes `.watch_point`); superficie
    pública sin cambios.
  - `watch_point.py` original eliminado tras verificar que no quedaban referencias externas.
- `discord/send_to_discord.py`: extraída la lógica de envío a `discord/webhook.py`
  (clase `DiscordSender`: cola de lote, compresión a WebP, respaldo individual, limpieza de
  temporales). `send_to_discord.py` queda como el nodo `PreviewImageWithDiscord`, que
  delega en `self.sender` (`DiscordSender`); se retiraron los imports `requests`/`io`, ya
  sin uso directo en el nodo.

### Resultados / verificación

- `compileall` de `watchpoint/`, `discord/` y de todo `GmorksNodes/`: **exit 0**.
- `pytest ../tests`: 84 pasan, 2 fallos en `test_editor_backup.py` — **no relacionados**
  con esta etapa (módulo `character_library`, no tocado en E5; fallos preexistentes por
  comparación de rutas con acentos/separadores en Windows).
- Recursos de Watch Point (`watchpoint_settings.json`, `preview_monitor_icon.png`) siguen
  junto al subpaquete; las rutas `core_paths.resource(__file__, ...)` no cambian porque
  los módulos nuevos siguen viviendo en `watchpoint/`.
- **Verificación en runtime (confirmada por el usuario):** carga real reforzada en ComfyUI
  **sin problemas** (ventana flotante, cambio de monitor, cierre/minimizado, shutdown al
  cerrar ComfyUI, envío a Discord individual y por lote).

### Archivos creados en E5

- `watchpoint/logger.py`, `watchpoint/settings.py`, `watchpoint/dialogs.py`,
  `watchpoint/windows.py`, `watchpoint/node.py`
- `discord/webhook.py`

### Archivos modificados en E5

- `watchpoint/__init__.py` (reexporta desde `.node`)
- `discord/send_to_discord.py` (delega en `DiscordSender`)

### Archivos eliminados en E5

- `watchpoint/watch_point.py`

***

## Etapa 6 — Prefijos de ruta HTTP `Gmorks`

**Fecha de finalización:** 2026-12-01
**Tipo:** bajo-medio riesgo (cambia rutas HTTP; requiere actualizar Python y JS a la vez
para no desalinear backend y frontend). Resuelve el hallazgo T7 de `ANALYSIS.md`
("Prefijos de ruta dispares").

### Tareas completadas

- `character_library/editor_routes.py`: `PREFIX` pasó de `/character_library` a
  `/gmorks/character_library` (y los comentarios de cada handler, ya que documentan
  la ruta). Las 13 rutas quedan bajo el nuevo prefijo.
- `wp_list/list_cycler.py`: la ruta del botón RESET pasó de `/wp/list_cycler/reset` a
  `/gmorks/wp/list_cycler/reset`.
- `web/editor_dialog.js`: los 16 usos literales de `/character_library/...` (en `call(...)`
  y `urlFor(...)`, cubriendo listar, leer/guardar, crear, papelera, copiar a todos,
  referencias, miniaturas, avatar y respaldo/restauración) actualizados a
  `/gmorks/character_library/...`.
- `web/wp_list_buttons.js`: el `fetchApi` del botón RESET actualizado a
  `/gmorks/wp/list_cycler/reset`.
- `tests/test_editor_api.py`, `tests/test_editor_backup.py`, `tests/test_editor_2b.py`:
  las rutas HTTP usadas por los tests (vía `TestClient`) actualizadas al nuevo prefijo,
  para que sigan ejercitando las rutas reales registradas por `editor_routes.register()`.
- La ruta `/view` (servida por el núcleo de ComfyUI, no por la suite) no se tocó.

### Resultados / verificación

- `compileall` de todo `GmorksNodes/`: **exit 0**.
- `node --check` de `editor_dialog.js`, `wp_list_buttons.js`, `character_library_editor.js`:
  **exit 0**.
- `pytest ../tests`: 84 pasan; los mismos 2 fallos de `test_editor_backup.py` documentados
  en la Etapa 5 (portabilidad a Windows del propio test, no relacionados con el prefijo de
  ruta) siguen presentes sin cambios.
- **Verificación en runtime (confirmada por el usuario):** carga real en ComfyUI
  **sin problemas** (editor de personajes abre/lista/guarda/sube referencias/descarga y
  restaura respaldo; botón RESET del Smart List Cycler limpia el estado).

### Archivos modificados en E6

- `character_library/editor_routes.py`
- `wp_list/list_cycler.py`
- `web/editor_dialog.js`
- `web/wp_list_buttons.js`
- `tests/test_editor_api.py`, `tests/test_editor_backup.py`, `tests/test_editor_2b.py`
- `README.md` (rutas documentadas)

***


## Etapa R — Reintegración de ComfyUI-CharacterLibrary_7 (v0.6.0) a GmorksNodes

**Tipo:** medio riesgo (reemplaza el subpaquete `character_library/` y su JS por la v7; no cambia `node_id`, claves de registro ni rutas HTTP).

### Tareas completadas
- Copiados los módulos de v7 a `character_library/` y aplicado de nuevo lo de E3 sobre ellos:
  - límites movidos a `constants.py` (el real de la suite); `editor_api`, `editor_backup`, `editor_refs`, `editor_routes` leen `constants.X`.
  - `library_store`: `write_json_atomic` viene de `core.atomic_io` (se reexporta, `store.write_json_atomic` sigue existiendo); copia local eliminada.
  - `editor_characters` / `editor_refs`: nombres libres vía `unique_stamped_path` (mismo patrón `nombre__fecha[_n]`).
  - 4 `print` → `log.warning` (`library_store`, `character_logic`).
  - `library_root()` (modo fuera de ComfyUI): ahora sube desde `core_paths.package_root()`; el `parents[2]` de v7 apuntaba a `custom_nodes`, no a ComfyUI.
- `character_library/__init__.py` reducido (sin `comfy_entrypoint`; el registro sigue en el `__init__.py` raíz).
- JS: `character_library_editor.js` y `editor_dialog.js` de v7 sin cambios.
- Tests de v7 movidos fuera del paquete (`tests/`), con imports apuntando a `GmorksNodes/character_library` y límites parcheados vía `constants`.

### Resultados / verificación
- `compileall` OK; `node --check` OK en los 2 JS.
- Tests: 82 pasan, 0 omitidos (con `aiohttp` instalado). Mismo conteo que v7 original.
- Import en modo paquete (relativo) OK.
- Pendiente de confirmar por el usuario: carga real en ComfyUI (6 nodos, 13 rutas, editor abre/guarda).

### Problemas encontrados y resolución
- Nombres iguales con valores distintos en v7 (`MAX_ENTRIES` 200/2000, `MAX_NAME_LEN` 100/150): se usan los nombres ya definidos en `constants.py` (`MAX_ENTRIES` / `MAX_ZIP_ENTRIES`, `MAX_LABEL_LEN` / `MAX_IMAGE_NAME_LEN`).
- Un test comprobaba la palabra "Aviso" en consola; ahora cuenta "WARNING" (prefijo del log unificado).
***

## Tareas pendientes

| #   | Tarea                                                                                         | Etapa | Prioridad | Estado         |
| --- | --------------------------------------------------------------------------------------------- | ----- | --------- | -------------- |
| P1  | Verificar en runtime: botón RESET y ventana flotante con consola limpia                       | E1    | Alta      | **Completada** |
| P2  | Traducir comentarios/docstrings de `send_to_discord.py` y `watchpoint-floating.js` al español | E2    | Media     | **Completada** |
| P3  | Unificar indentación (Python 4 / JS 2)                                                        | E2    | Media     | **Completada** |
| P4  | Crear `core/` (`logging`, `paths`, `atomic_io`) y migrar usos                                 | E3    | Media     | **Completada** |
| P5  | Crear `character_library/constants.py` y unificar límites                                     | E3    | Media     | **Completada** |
| P6  | Renombrar extensiones JS a `Gmorks.*`                                                         | E4    | Media     | **Completada** |
| P7  | Dividir `watchpoint/watch_point.py` en módulos                                                | E5    | Media     | **Completada** |
| P8  | Separar la lógica de envío en `send_to_discord.py`                                            | E5    | Baja      | **Completada** |
| P9  | (Opcional) Prefijos de ruta HTTP `/gmorks/...`                                                | E6    | Baja      | **Completada** |
| P10 | Limpieza opcional de artefactos/procesos colgados de arranques en `E:\ComfyUI`                | —     | Baja      | Pendiente      |

**Intocables (no renombrar nunca):** `node_id`, claves de `NODE_CLASS_MAPPINGS`, nombres
visibles de nodo y la estrategia de registro V1+V3 por diccionario (ver T11).

***

## Plantilla para nuevas entradas

```
## Etapa N — <título>

**Fecha de finalización:** YYYY-MM-DD HH:MM
**Tipo:** <bajo/medio/alto riesgo>

### Tareas completadas
- ...

### Resultados / verificación
- ...

### Problemas encontrados y resolución
- ...

### Archivos modificados
- ...
```
