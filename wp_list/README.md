# wp_list

## Propósito y alcance

Subpaquete que implementa el nodo **WPSmartListCycler** (API V1): un ciclista de listas integers con estado persistente en disco. Ofrece tres modos de selección — `increment-wrap` (recorre en orden cíclico), `random-shuffled` (baraja tipo bolsa sin repetición) y `fixed` (índice fijo). Expone además una ruta HTTP POST para resetear el estado de un nodo individual desde el frontend.

## Relaciones con core/ y otros módulos

| Qué se importa | De dónde | Uso |
|---|---|---|
| `logging` (alias `log`) | `..core.logging` (`core/logging.py`) | `log.error()` para fallos de escritura; `log.debug()` para trazas de ejecución y barajeo. |
| `paths` (alias `core_paths`) | `..core.paths` (`core/paths.py`) | `core_paths.data_dir()` para resolver la ruta de `data/list_state.json`. |

**No hay relación** con `core/atomic_io.py`, `watchpoint/`, `character_library/`, `character_lora/`, `discord/` ni con `web/`.

Dependencias externas de terceros: `PromptServer` (ComfyUI server) y `aiohttp.web`.

## Puntos de entrada (nodos, rutas o funciones clave)

- **Nodo**: `WPSmartListCycler` en `list_cycler.py`.
  - Categoría: `Gmorks/Logic`.
  - Entradas: `list_string` (CSV de ints), `mode` (selección), `fixed_index` (INT 0–1000), `seed` (INT). Oculto: `unique_id`.
  - Salidas: `index` (INT), `index_as_string` (STRING).
  - Método principal: `get_next_value()`.
  - `IS_CHANGED` retorna `random.random()` → siempre invalida la caché de ComfyUI.

- **Ruta HTTP**: `POST /gmorks/wp/list_cycler/reset` (en `list_cycler.py`).
  - Recibe `{"node_id": "..."}`, elimina la entrada del nodo del estado persistente.

- **Registro**: `__init__.py` expone `NODE_CLASS_MAPPINGS` y `NODE_DISPLAY_NAME_MAPPINGS` para que `__init__.py` de la raíz los consuma.

## Datos, límites y configuración

- **Archivo de estado**: `GmorksNodes/data/list_state.json` (ruta resuelta vía `core_paths.data_dir()`).
- **Formato**: JSON con clave = `unique_id` del nodo, valor = `{"last_idx": int, "shuffled_list": list[int]}`.
- **Persistencia**: lectura/escritura directa con `json.load` / `json.dump` (sin escritura atómica; usa `save_state` con try/except).
- **Límites**: ningún límite explícito de tamaño de lista ni de cantidad de nodos registrados; el archivo crece con cada `unique_id` distinto.
- **Reset**: solo vía la ruta POST; no hay TTL ni limpieza automática.

## Cuándo abrir el código fuente

- Para modificar la lógica de selección o agregar un nuevo modo de ciclado → `list_cycler.py`, método `get_next_value()`.
- Para cambiar la ruta o formato del archivo de estado → `list_cycler.py`, `__init__()` y `load_state()`/`save_state()`.
- Para ajustar el comportamiento del reset → `list_cycler.py`, función `reset_node_state()` (línea 105).
- Para agregar entradas/salidas al nodo → `list_cycler.py`, `INPUT_TYPES()` y `RETURN_TYPES`/`RETURN_NAMES`.