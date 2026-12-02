# Análisis del codebase — GmorksNodes

> Documento de trabajo. Revisa el estado actual de la suite, componente por componente,
> y propone recomendaciones concretas de refactorización. No es la versión final.

**Fecha de revisión:** 2026-11-26
**Alcance:** paquete `GmorksNodes/` completo (código Python, widgets JS, datos y configuración).
**Restricción rectora:** los nodos ya están probados y operativos → toda refactorización
debe **preservar la funcionalidad sin regresiones**.

---

## 1. Resumen ejecutivo

La suite está **funcionalmente completa y verificada** (carga con el cargador real de
ComfyUI, registra 6 nodos, 4 categorías `Gmorks/*` y 13 rutas HTTP del editor).

- **30 archivos**: 20 `.py`, 5 `.js`, más datos (`list_state.json`), configuración
  (`config.ini`, `watchpoint_settings.json`), un icono PNG y un `requirements.txt`.
- **~5.100 líneas** en total (el 60 % concentrado en `watch_point.py` y los JS de Watch Point).
- **Arquitectura actual:** un paquete raíz que unifica **subpaquetes por herramienta
  original**, con un único `web/` servido por `WEB_DIRECTORY`.

**Veredicto de viabilidad:** la refactorización integral es **viable y recomendable**,
pero debe hacerse por **etapas incrementales** y verificando la carga real en cada paso.
No hay dependencias cruzadas ocultas entre subpaquetes, por lo que se pueden tocar de
forma aislada. El riesgo principal **no** es funcional, sino de *deriva* (mezcla de
idiomas, estilos y convenciones) y de *duplicación* de utilidades.

---

## 2. Inventario de archivos

| Archivo | Líneas | Rol |
|---|---:|---|
| `__init__.py` | 69 | Punto de entrada: registra nodos V1+V3, web y rutas |
| `character_lora/character_lora_loader.py` | 157 | Nodo V1 `CharacterLoraSlot` + caché de LoRAs |
| `character_lora/__init__.py` | 7 | Reexporta el registro |
| `character_library/nodes.py` | 118 | Nodos V3 `GmorksCharacterLibrary` / `GmorksCharacterRefs` |
| `character_library/character_logic.py` | 170 | Lógica pura de prompt/outfit/accesorio/referencia |
| `character_library/library_store.py` | 132 | Almacenamiento en disco + huella + escritura atómica |
| `character_library/editor_api.py` | 180 | Leer/guardar con revisión, validación y respaldo |
| `character_library/editor_characters.py` | 112 | Crear, duplicar, papelera, "copiar a todos" |
| `character_library/editor_refs.py` | 150 | Imágenes de referencia del editor |
| `character_library/editor_backup.py` | 235 | Respaldo/restauración zip con validación estricta |
| `character_library/editor_routes.py` | 163 | 13 rutas HTTP `/character_library/*` |
| `character_library/migrate_csv.py` | 93 | Script de importación desde CSV |
| `character_library/check_against_csv.py` | 59 | Script de prueba de aceptación |
| `character_library/__init__.py` | 8 | Reexporta (vacío funcionalmente) |
| `wp_list/list_cycler.py` | 99 | Nodo V1 `WPSmartListCycler` + ruta de reset |
| `wp_list/__init__.py` | 10 | Reexporta el registro |
| `watchpoint/watch_point.py` | 1.197 | Nodo V1 `WatchPoint` + ventana flotante Tkinter |
| `watchpoint/__init__.py` | 9 | Reexporta el registro + limpieza global |
| `discord/send_to_discord.py` | 443 | Nodo V1 `PreviewImageWithDiscord` |
| `discord/__init__.py` | 5 | Reexporta el registro |
| `web/character_library_editor.js` | 34 | Botón "Edit character" |
| `web/editor_dialog.js` | 624 | Diálogo del editor de personajes |
| `web/prompt_cleaner.js` | 200 | Extensión Prompt Cleaner |
| `web/watchpoint-floating.js` | 715 | Ventana flotante de previsualización |
| `web/wp_list_buttons.js` | 34 | Botón "RESET STATE" |

---

## 3. Hallazgos transversales

| # | Hallazgo | Severidad | Impacto |
|---|---|---|---|
| T1 | **Idioma mixto.** Casi todo el Python está en español, pero `send_to_discord.py` (docstrings/comentarios) y `watchpoint-floating.js` (comentarios + 22 `console.log`) están en inglés. | Media | Legibilidad, mantenimiento |
| T2 | **Nombres de extensión JS sin prefijo unificado.** Conviven `Gmorks.CharacterLibraryEditor`, `WatchPoint.FloatingPreview`, `WatchPoint.ListCyclerButtons` y `PromptCleaner`. | Baja | Consistencia |
| T3 | **Indentación dispar.** El Python usa mayoritariamente 4 espacios (las líneas a 2 son viñetas de docstring); en JS, 4 de 5 archivos usan 2 espacios, salvo `watchpoint-floating.js` (4). Convención adoptada: **Python 4 / JS 2**. | Baja | Diffs, estilo |
| T4 | **`DEBUG` sin declarar** en `wp_list_buttons.js:23` (`if (DEBUG)`). En runtime lanza `ReferenceError` silencioso que anula el resaltado de feedback. | **Media** (bug latente, no rompe el reset) | UX del botón |
| T5 | **Logs de depuración en producción.** `DEBUG = True` en `list_cycler.py:7`; 22 `console.log` en `watchpoint-floating.js`. | Media | Ruido en consola |
| T6 | **Patrón `try/except ImportError` repetido** en los 6 módulos del editor para permitir el uso "como script suelto". Es correcto pero verboso y frágil. | Baja | Duplicación |
| T7 | **Prefijos de ruta dispares.** `/character_library/*`, `/wp/list_cycler/reset`, `/view`. | Baja | Consistencia |
| T8 | **Límites/tamaños duplicados** (`MAX_JSON`, `MAX_IMAGE`, `MAX_ENTRIES`) replicados entre `editor_backup.py` y `editor_refs.py`. | Baja | Deriva de valores |
| T9 | **Utilidades repetidas:** generación de sello temporal con contador (`trash_folder`, `_archive`), escritura atómica de JSON (resuelta en `library_store`) y lectura de JSON tolerante al BOM. | Baja | Duplicación |
| T10 | **`document.execCommand("insertText")`** en `prompt_cleaner.js` (API obsoleta) con fallback manual. | Baja | Futura incompatibilidad |
| T11 | **Registro V1+V3.** Los nodos V3 se suman a `NODE_CLASS_MAPPINGS` (clave = `node_id`) por el `if/elif` del cargador. **Debe preservarse.** | **Alta** (crítico) | Carga de nodos |

---

## 4. Análisis por componente

### 4.1 `__init__.py` (raíz)

**Estado:** correcto y crítico. Registra las rutas del editor, los nodos V1 de cada
subpaquete y los dos nodos V3 vía diccionario; define `WEB_DIRECTORY = "./web"`.

**Observaciones**
- El bloque de rutas usa `try/except Exception` que silencia cualquier fallo: bien para
  no romper la carga, pero conviene registrar el error con más detalle (tipo + traceback corto).
- Mezcla importaciones de "coordinación" (server/PromptServer) con las de nodos en el mismo archivo.

**Recomendaciones**
- Extraer el registro de rutas a una función `_register_routes()` con su propio manejo de errores.
- Mantener el orden actual (rutas → nodos → `WEB_DIRECTORY`) y **no** introducir
  `comfy_entrypoint` (rompería el registro por el `if/elif`).

### 4.2 `character_lora`

**Estado:** limpio. Buena separación de helpers (`_fail`, `_read_lora_file`, `_apply_lora`),
caché global `_LORA_CACHE` (OrderedDict) con tope `MAX_CACHED_LORAS`.

**Observaciones**
- `STRICT_MODE = True` y `DEBUG`-like flags como constantes de módulo poco documentadas.
- Sin docstring a nivel de función en los helpers privados (sí en `apply_character_loras`).

**Recomendaciones**
- Documentar el efecto de `STRICT_MODE` (¿lanza o solo avisa?) en el propio código.
- Homogeneizar los docstrings de los helpers privados.

### 4.3 `character_library` (núcleo)

Es el subpaquete más grande y el mejor estructurado: separa **nodos (V3)**,
**lógica pura** (`character_logic`), **almacenamiento** (`library_store`),
**API de edición** (`editor_api` + `editor_*`) y **transporte** (`editor_routes`).

**Lo que está bien**
- `library_store` es la única dependencia de bajo nivel y no depende de ComfyUI.
- Escritura atómica centralizada (`write_json_atomic`) y respaldo `.bak`.
- Validación de seguridad sólida: `is_safe_name`, comprobación de que la carpeta queda
  dentro de la biblioteca, rechazo de rutas sospechosas en el zip, límites de tamaño.
- Rutas que escriben protegidas por cabecera `X-Character-Library` + validación de `Origin`/`Host`.

**Observaciones**
- El patrón `try: from . import X except ImportError: import X` se repite en 6 archivos.
- `editor_backup.py` reutiliza límites de `editor_refs.MAX_UPLOAD` pero redefine
  `MAX_ENTRIES`, `MAX_JSON` propios; conviene un módulo de constantes.
- `editor_routes._json_post` es una buena fábrica; el patrón se podría generalizar a
  todas las rutas POST (hoy `upload_ref` y `restore_backup` son casos especiales por leer bytes).
- Los scripts `migrate_csv.py` y `check_against_csv.py` viven dentro del subpaquete;
  su "modo script" convive con el "modo paquete".

**Recomendaciones**
- Centralizar los imports relativos en un pequeño módulo `_imports.py` o adoptar
  imports siempre relativos y dejar el "modo script" solo en los dos scripts.
- Crear `character_library/constants.py` con los límites compartidos.
- Añadir docstrings a nivel de función en las API (`*_api`) —hoy tienen comentarios
  de línea, no docstrings— para uniformar con la convención del usuario.

### 4.4 `wp_list`

**Estado:** funcional. `DEBUG = True` (línea 7) activo; `IS_CHANGED` devuelve `random.random()`
(correcto para forzar reejecución). Ruta `POST /wp/list_cycler/reset` definida en el módulo
usando `PromptServer.instance` en tiempo de import.

**Observaciones**
- `DEBUG = True` en producción (T5).
- Logs con prefijo `WP_Log:` en inglés dentro de un archivo con comentarios en español.
- La ruta se registra al importar el módulo; depende del orden de carga de `main.py`
  (funciona, pero es implícito).
- `data/list_state.json` se resuelve con `os.path.dirname(os.path.dirname(__file__))` → `data/`.

**Recomendaciones**
- Apagar `DEBUG` o derivarlo de una variable de entorno.
- Unificar idioma de logs al español (o al inglés en toda la suite; ver §5 de T1).
- Documentar la dependencia de orden de carga de `PromptServer`.

### 4.5 `watchpoint`

**Estado:** el componente más pesado (1.197 líneas en un solo archivo). Contiene:
`ShutdownRegistry`, `WatchPointLogger`, `Tooltip`, `SettingsManager`, `WindowManager`
(singleton con hilos, watchdog y limpieza por monitor), `WatchPoint` (nodo V1),
`WatchPointWindow` (Tkinter) y `WatchPointSettingsDialog`.

**Lo que está bien**
- Registro de apagado (`ShutdownRegistry`) y watchdog para no dejar ventanas colgadas.
- `SettingsManager` con archivo `watchpoint_settings.json` junto al módulo.
- Exporta `cleanup_all_watchpoints` para el cierre.

**Observaciones**
- **Monolito**: 7 clases con responsabilidades muy distintas en un archivo.
- Estilo denso: varios métodos de una línea (`def _zoom_in(self): ...`), difícil de leer.
- Mezcla de idiomas y comentarios mínimos.
- Acoplamiento Tkinter ↔ lógica ↔ hilos dentro del mismo módulo.

**Recomendaciones** (mayor esfuerzo, mayor beneficio)
- **Dividir en módulos**: `watchpoint/logger.py`, `watchpoint/settings.py`,
  `watchpoint/windows.py` (WindowManager + WatchPointWindow), `watchpoint/dialogs.py`,
  `watchpoint/node.py` (WatchPoint). Mantener `__init__.py` reexportando igual que hoy.
- Esta división **no cambia comportamiento** si se conservan los nombres exportados.
- Normalizar el estilo de los métodos de una línea (expandir a varias líneas).

### 4.6 `discord`

**Estado:** funcional. Lee `config.ini` desde `os.path.dirname(__file__)`. **No** define
rutas HTTP (el botón JS roto ya se eliminó). Documentación interna en inglés.

**Observaciones**
- Docstrings y comentarios en inglés (T1).
- Lógica de acumulación de batch (`image_queue`, `batch_size`) mezclada con el nodo.
- Manejo de errores de red: conviene confirmar que nunca lanza hacia el grafo.

**Recomendaciones**
- Traducir/uniformar comentarios.
- Separar la lógica de envío (webhook, batch) de la clase del nodo.
- Verificar y documentar que un fallo de webhook no rompe la ejecución del grafo.

### 4.7 `web/` (JavaScript)

**Estado:** 5 archivos, ~1.600 líneas. Conviven dos estilos claros:
- **Español, 2 espacios, comentario en cada línea** (`character_library_editor.js`,
  `editor_dialog.js`, `wp_list_buttons.js`, `prompt_cleaner.js`).
- **Inglés, 4 espacios, emojis en logs** (`watchpoint-floating.js`).

**Observaciones**
- `editor_dialog.js` no es una extensión: exporta `openCharacterEditor` e inyecta
  `request`/`urlFor`; buen diseño (evita acoplar el diálogo a la API global).
- `wp_list_buttons.js`: `DEBUG` sin declarar (T4) y `fetch` sin `.catch()` ni `Content-Type`.
- `watchpoint-floating.js`: singletons correctos, pero mucho `console.log`.

**Recomendaciones**
- Declarar `DEBUG` (o quitarlo) y añadir manejo de error al `fetch` de `wp_list_buttons.js`.
- Retirar/depurar `console.log` de `watchpoint-floating.js` tras un flag.
- Unificar indentación (**Python 4 / JS 2**) y comentarios al español.
- Prefijar todas las extensiones con `Gmorks.` (ver plan §3).

---

## 5. Riesgos de refactorización

| Riesgo | Probabilidad | Mitigación |
|---|---|---|
| Romper el registro V1+V3 | Media | No tocar la estrategia de `NODE_CLASS_MAPPINGS`; verificar carga real tras cada etapa |
| Cambiar nombres de nodo/ID (rompe workflows guardados) | Media | Congelar `node_id`/`NODE_CLASS_MAPPINGS`; refactorizar solo el interior |
| Mover archivos rompe rutas relativas (`config.ini`, settings, icono, datos) | Media | Verificar rutas por `__file__` después de cada movimiento |
| Regresión Tkinter (hilos/ventanas) al dividir `watch_point.py` | Baja-Media | Dividir por copia y comparar comportamiento; conservar símbolos exportados |
| Pérdida de funcionalidad por "limpieza" | Baja | No eliminar código sin marcar; cambios pequeños y verificables |

---

## 6. Priorización sugerida

**Alto impacto / bajo esfuerzo (hacer primero)**
1. Corregir `DEBUG` sin declarar en `wp_list_buttons.js` (T4).
2. Apagar logs de depuración / `DEBUG` (T5).
3. Unificar idioma de comentarios y logs (T1).

**Alto impacto / esfuerzo medio**
4. Prefijo único `Gmorks.` en extensiones JS (T2).
5. Módulo de constantes compartidas en `character_library` (T8).
6. Docstrings de función uniformes en las `*_api` y helpers.

**Esfuerzo alto (planificar aparte)**
7. Dividir `watch_point.py` en módulos (4.5).
8. Dividir la lógica de `send_to_discord.py`.

**No tocar**
9. Estrategia de registro V1+V3 (T11) y todos los `node_id`/IDs de nodo.

---

## 7. Conclusión

El codebase es **coherente en su arquitectura de carpetas** y **sólido en seguridad y
manejo de errores**, con una lógica pura bien aislada (`character_logic`, `library_store`).
Las carencias son de **homogeneidad** (idioma, estilo, prefijos, constantes) y de
**tamaño de algunos módulos** (`watch_point.py`).

Por lo tanto, la refactorización integral es **viable**, con la condición de ejecutarla
de forma **incremental y verificada**, y de tratar como **intocables** los identificadores
de nodo y la estrategia de registro. El detalle de cómo hacerlo está en
[`REFACTOR_PLAN.md`](REFACTOR_PLAN.md).
