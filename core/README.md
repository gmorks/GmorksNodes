# core - Utilidades compartidas de la suite GmorksNodes

Capa base de la suite: logging unificado, resolución de rutas y E/S JSON atómica.
No depende de ComfyUI ni de ningún otro subpaquete (solo librería estándar), por
lo que sirve tanto dentro de ComfyUI como en scripts sueltos.

## Responsabilidad de la carpeta

- **Logging unificado**: un único formato de mensajes (`[GmorksNodes] ...`) y un
  interruptor global de depuración controlado por variable de entorno.
- **Rutas**: cálculo central de rutas relativas a los archivos del paquete, para
  no repetir `os.path.dirname(__file__)` en cada módulo.
- **E/S de datos**: lectura tolerante y escritura atómica de JSON, más utilidades
  de nombres con sello de tiempo (papelera / archivo de imágenes).

Fuera de alcance: nodos de ComfyUI, UI web, lógica de dominio (personajes,
listas, historial).

## Mapa de archivos y contratos

| Archivo | Qué expone | Contrato |
|---|---|---|
| `__init__.py` | `__all__ = ["logging", "paths", "atomic_io"]` | Superficie pública de la carpeta; cualquier módulo nuevo debe declararse aquí. |
| `logging.py` | `PREFIX`, `DEBUG`, `debug()`, `info()`, `warning()`, `error()` | Todo mensaje sale con el prefijo `[GmorksNodes]`. `debug()` solo imprime si `GMORKS_DEBUG` es `1/true/yes/on`. `DEBUG` se lee **una vez al importar**, así que la variable debe fijarse antes de arrancar ComfyUI. El resto de niveles se imprime siempre. |
| `paths.py` | `package_root()`, `module_dir(module_file)`, `data_dir()`, `resource(module_file, *parts)` | `package_root()` = carpeta que contiene `__init__.py` de la suite. `data_dir()` = `GmorksNodes/data` y **no la crea**: quien escribe debe hacer `mkdir`. `resource()` resuelve recursos junto al módulo que pasa su `__file__` (p. ej. `discord/config.ini`). |
| `atomic_io.py` | `read_json(path, default=None)`, `write_json_atomic(path, data, indent=2)`, `timestamp()`, `unique_stamped_path(folder, stem, suffix="")` | `read_json` lee en `utf-8-sig` (tolera BOM); si el archivo falta o el JSON está roto devuelve `default` **solo si se pasó** `default`, si no relanza. `write_json_atomic` escribe a un temporal en la misma carpeta y hace `os.replace` (nunca deja JSON a medias); crea la carpeta destino y limpia el temporal si falla. `unique_stamped_path` devuelve una ruta **que aún no existe** con el patrón `stem__YYYYMMDD-HHMMSS[_n]suffix`; no crea carpetas. |

## Consumidores / Módulos vinculados

Consumo típico: `from ..core import logging as log` (y a veces `paths as core_paths`).

- [`__init__.py`](file:///f:/CleanNodes/GmorksNodes/__init__.py#L20) - `core.logging` para los avisos al cargar la suite.
- `character_library/` - `library_store.py` usa `logging`, `paths` (`package_root()`) y `write_json_atomic` (lo reexporta como `store.write_json_atomic`); `character_logic.py` usa `logging`; `editor_characters.py` y `editor_refs.py` usan `unique_stamped_path`.
- `character_lora/character_lora_loader.py` - `logging`.
- `wp_list/list_cycler.py` - `logging` y `paths` (`data_dir()` para `data/list_state.json`).
- `watchpoint/` - `history.py` y `discord_send.py` usan `paths` (`data_dir()`, `package_root()`); `logger.py` usa `logging`.
- `discord/send_to_discord.py` - `logging` y `paths`; `discord/webhook.py` - `logging`.

Varios módulos de `character_library` hacen `try: from ..core ...` con un
`except ImportError` que inserta la raíz del paquete en `sys.path` y hace
`from core ...`, para poder ejecutarse también como script suelto.

## Reglas al editar

- **Sin dependencias externas**: solo librería estándar. Nada de `aiohttp`,
  `PIL`, `numpy`, `requests` ni imports de ComfyUI (`server`, `nodes`,
  `folder_paths`).
- **Sin imports de otros subpaquetes**: `core` no puede importar de
  `character_library`, `watchpoint`, `discord`, etc. Es la capa más baja.
- **No romper firmas existentes**: hay consumidores de todos los símbolos
  listados arriba; un cambio de firma rompe varios subpaquetes a la vez.
- **Rutas siempre por `paths`**: no usar rutas relativas al CWD ni duplicar
  `os.path.dirname(__file__)`; usar `package_root()` / `data_dir()` /
  `resource()`.
- **Escrituras de JSON siempre atómicas**: usar `write_json_atomic`, no
  `json.dump` directo, para evitar estados a medias tras un corte.
- **Mensajes de log**: pasar por `logging.*`, no usar `print()` suelto ni
  añadir prefijos nuevos distintos de `PREFIX`.
- **Archivo nuevo**: añadirlo a `__all__` en `__init__.py` y documentarlo en la
  tabla de esta página.