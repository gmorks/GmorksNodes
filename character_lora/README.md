# character_lora

## Propósito y alcance

Subpaquete que implementa el nodo **CharacterLoraSlot** (API V1, BETA): un nodo "chico por personaje" que carga hasta 3 LoRAs con su `strength_model`. Se encadena (nodo personaje 1 → nodo 2 → …) y solo actúa cuando el `name` recibido coincide (case-insensitive) con el `character` configurado; en caso contrario es transparente y deja pasar `model`, `clip` y `lora_stack` sin cambios. La salida `lora_stack` es compatible con CR Apply LoRA Stack y LoraManager.

## Relaciones con core/ y otros módulos

| Qué se importa | De dónde | Uso |
|---|---|---|
| `logging` (alias `log`) | `..core.logging` (`core/logging.py`) | `log.debug()`, `log.warning()`, `log.error()` en carga, aplicación y fallos de LoRAs. |

**No hay relación** con `core/paths.py`, `core/atomic_io.py`, `watchpoint/`, `character_library/`, `discord/`, `wp_list/` ni con `web/`.

Dependencias externas: `comfy.sd` y `comfy.utils` (aplicación y lectura de LoRAs), `folder_paths` (resolución de rutas de modelos ComfyUI), stdlib (`os`, `collections.OrderedDict`, `typing`).

## Puntos de entrada (nodos, rutas o funciones clave)

- **Nodo**: `CharacterLoraSlot` en `character_lora_loader.py`.
  - Categoría: `Gmorks/Characters`.
  - Entradas obligatorias: `model` (MODEL), `clip` (CLIP), `character` (STRING), `lora_1..3` (dropdown de loras), `strength_1..3` (FLOAT −20…20). Opcionales: `name` (STRING, `forceInput`), `lora_stack` (LORA_STACK).
  - Salidas: `model` (MODEL), `clip` (CLIP), `lora_stack` (LORA_STACK o `None`).
  - Método principal: `apply_character_loras()`.
  - Helper privado: `_build_entries()` arma las tuplas `(lora_name, strength_model, strength_clip)`.

- **Funciones auxiliares** (módulo, no métodos del nodo):
  - `_read_lora_file()` — lectura con caché LRU.
  - `_apply_lora()` — aplicación a `(model, clip)`.
  - `_fail()` — reporte de error con detención condicional (`STRICT_MODE`).

- **Registro**: `__init__.py` reexporta `NODE_CLASS_MAPPINGS` y `NODE_DISPLAY_NAME_MAPPINGS` desde `character_lora_loader.py`.

- **Rutas HTTP**: ninguna.

## Datos, límites y configuración

- **Constantes de módulo** (en `character_lora_loader.py`):
  - `LORAS_PER_NODE = 3` — slots de LoRA por nodo.
  - `CLIP_STRENGTH = 1.0` — fuerza fija sobre CLIP (sin widget).
  - `MAX_CACHED_LORAS = 6` — entradas en la caché LRU (cada LoRA ~100–200 MB).
  - `STRICT_MODE = True` — detiene la ejecución si un LoRA falla; `False` solo avisa y sigue.
- **Caché**: `_LORA_CACHE` (`OrderedDict` global, compartido entre todas las instancias del nodo). Clave = `(ruta, mtime)` → se relee si el archivo cambia. Desalojo LRU al superar `MAX_CACHED_LORAS`.
- **Persistencia**: ninguna (solo estado en RAM).
- **Límites**: sin límite de nodos encadenados; la caché es el único control de consumo de memoria.

## Cuándo abrir el código fuente

- Para agregar un nuevo slot de LoRA o cambiar `LORAS_PER_NODE` → `character_lora_loader.py`, constantes y `INPUT_TYPES()`.
- Para modificar la lógica de coincidencia o el encadenamiento → `character_lora_loader.py`, `apply_character_loras()`.
- Para ajustar la caché (tamaño, clave) → `character_lora_loader.py`, `_read_lora_file()` y `_LORA_CACHE`.
- Para cambiar la política de error (detener vs. seguir) → `character_lora_loader.py`, `STRICT_MODE` y `_fail()`.
- Para depurar LoRAs que no se aplican → `character_lora_loader.py`, `_apply_lora()` y los `log.debug()` de `apply_character_loras()`.