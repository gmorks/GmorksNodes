# character_library

## Propósito y alcance

Biblioteca de personajes para ComfyUI (suite GmorksNodes): cada personaje vive en su propia carpeta con un `character.json` (datos, outfits, accesorios) y una subcarpeta `refs/` con sus imágenes de referencia.

El subpaquete provee dos nodos V3 de ComfyUI (`📚 Character Library` y `🖼️ Character Refs`) y un editor web completo para gestionar personajes sin tocar el JSON a mano: lectura/escritura con control de concurrencia, validación, miniaturas de referencias, respaldo/restauración de la biblioteca completa, papelera, duplicación y copia de outfits/accesorios a todos.

Incluye además dos utilidades de consola: `migrate_csv.py` (convierte un CSV existente en la biblioteca) y `check_against_csv.py` (prueba de aceptación que compara el prompt del nodo contra el workflow antiguo).

## Relaciones con core/ y otros módulos

### Desde core/
- `core.logging` (alias `log`): log unificado de la suite (prefijo `[GmorksNodes]`). Importado en [character_logic.py](file:///f:/CleanNodes/GmorksNodes/character_library/character_logic.py#L4,L12), [library_store.py](file:///f:/CleanNodes/GmorksNodes/character_library/library_store.py#L9,L18).
- `core.paths` (alias `core_paths`): rutas relativas al paquete (usado para calcular la raíz de ComfyUI fuera de ComfyUI). Importado en [library_store.py](file:///f:/CleanNodes/GmorksNodes/character_library/library_store.py#L10,L19).
- `core.atomic_io.write_json_atomic`: guardado atómico de JSON. Importado en [library_store.py](file:///f:/CleanNodes/GmorksNodes/character_library/library_store.py#L11,L20) (reexportado como `store.write_json_atomic`).
- `core.atomic_io.unique_stamped_path`: nombre libre con fecha y hora. Importado en [editor_characters.py](file:///f:/CleanNodes/GmorksNodes/character_library/editor_characters.py#L9,L19) y [editor_refs.py](file:///f:/CleanNodes/GmorksNodes/character_library/editor_refs.py#L11,L21).

### Desde otros subpaquetes del monorepo
**Ninguno.** El subpaquete `character_library` no importa nada desde `web/` ni desde otros subpaquetes. Todas las relaciones son internas (entre sus propios módulos) y hacia `core/`.

### Dentro del propio subpaquete
Los módulos se importan entre sí de forma relativa (con fallback para scripts sueltos):
- `character_logic` ← importa `library_store`
- `library_store` ← no importa ningún otro módulo del subpaquete
- `editor_api` ← importa `character_logic`, `library_store`, `constants`
- `editor_backup` ← importa `editor_api`, `editor_characters`, `library_store`, `constants`
- `editor_characters` ← importa `editor_api`, `library_store`, `constants`
- `editor_refs` ← importa `editor_api`, `library_store`, `constants`
- `editor_routes` ← importa `editor_api`, `editor_backup`, `editor_characters`, `editor_refs`, `constants`
- `nodes` ← importa `character_logic`, `library_store`
- `migrate_csv` ← importa `library_store`
- `check_against_csv` ← importa `character_logic`, `migrate_csv`

### Desde ComfyUI
- `comfy_api.latest.io`: herramientas V3 para definir nodos. Importado en [nodes.py](file:///f:/CleanNodes/GmorksNodes/character_library/nodes.py#L6).
- `aiohttp.web`: servidor web que usa ComfyUI para las rutas del editor. Importado en [editor_routes.py](file:///f:/CleanNodes/GmorksNodes/character_library/editor_routes.py#L7).
- `folder_paths`: módulo propio de ComfyUI para obtener la carpeta "user". Importado condicionalmente en [library_store.py](file:///f:/CleanNodes/GmorksNodes/character_library/library_store.py#L39).

## Puntos de entrada (nodos, rutas o funciones clave)

### Nodos de ComfyUI (API V3)
- **`CharacterLibraryNode`** ([nodes.py](file:///f:/CleanNodes/GmorksNodes/character_library/nodes.py#L24-L93)): nodo principal "📚 Character Library". Arma el prompt completo del personaje (face, hair, body, outfit, accessories), expone el trigger word y el negativo, y devuelve la imagen de referencia como salida IMAGE.
- **`CharacterRefsNode`** ([nodes.py](file:///f:/CleanNodes/GmorksNodes/character_library/nodes.py#L101-L132)): nodo companion "🖼️ Character Refs". Saca las tres referencias de identidad (`face`, `body`, `uniform`) del personaje desde su carpeta `refs/`.

### Rutas del editor web
- Prefijo: `/gmorks/character_library`
- **GET `/characters`**: lista de personajes y nombres reservados
- **GET `/character?name=...`**: datos y revisión de un personaje
- **POST `/character`**: guardar un personaje (con control de conflictos por revisión)
- **POST `/character/create`**: crear personaje nuevo o duplicar uno existente
- **POST `/character/trash`**: enviar personaje a la papelera (`_trash/`)
- **POST `/entries/add_all`**: copiar un outfit o accesorio a todos los personajes que no lo tengan
- **GET `/refs?name=...`**: listar referencias de un personaje
- **GET `/ref_thumb?name=...&ref=...`**: miniatura PNG de una referencia
- **POST `/ref?name=...&ref=...&overwrite=1`**: subir una imagen de referencia
- **POST `/ref/rename`**: renombrar una referencia
- **POST `/ref/delete`**: archivar una referencia (la mueve a `refs/_old/`, no la borra)
- **GET `/backup`**: descargar el respaldo completo (zip)
- **POST `/backup/restore?mode=preview|add|replace`**: restaurar un respaldo

Registro de rutas: [editor_routes.py](file:///f:/CleanNodes/GmorksNodes/character_library/editor_routes.py#L151-L164)

### Funciones clave
- **`character_logic.build_character()`** ([character_logic.py](file:///f:/CleanNodes/GmorksNodes/character_library/character_logic.py#L86-L139)): arma todas las salidas del nodo (prompt completo, partes del outfit, accesorios, referencia).
- **`character_logic.gather_options()`** ([character_logic.py](file:///f:/CleanNodes/GmorksNodes/character_library/character_logic.py#L148-L169)): lee toda la biblioteca para llenar los dropdowns de los nodos.
- **`character_logic.build_refs()`** ([character_logic.py](file:///f:/CleanNodes/GmorksNodes/character_library/character_logic.py#L205-L212)): arma las tres rutas de imagen de `Character Refs`.
- **`library_store.library_root()`** ([library_store.py](file:///f:/CleanNodes/GmorksNodes/character_library/library_store.py#L34-L43)): devuelve la carpeta donde vive la biblioteca (respeta la variable de entorno `CHARACTER_LIBRARY_PATH`).
- **`library_store.library_fingerprint()`** ([library_store.py](file:///f:/CleanNodes/GmorksNodes/character_library/library_store.py#L117-L130)): huella SHA1 de toda la biblioteca (usada por los nodos para invalidar caché cuando algo cambió en disco).

### Scripts de consola
- **`migrate_csv.py`**: convierte un CSV en la biblioteca (una carpeta por personaje). Uso: `python migrate_csv.py --csv "ruta/al/csv"`.
- **`check_against_csv.py`**: prueba de aceptación que compara el prompt del nodo contra el workflow antiguo. Uso: `python check_against_csv.py --csv "ruta/al/csv"`.

## Datos, límites y configuración

### Estructura de datos
Cada personaje vive en una carpeta con:
- `character.json`: datos del personaje (nombre, trigger, face, hair_style, hair_color, body_type, expression, negative, default_outfit, outfits, accessories).
- `refs/`: subcarpeta con las imágenes de referencia (face, body, uniform, o cualquier otra).

Formato soportado: `config_version: 1`.

### Límites de configuración
Definidos en [constants.py](file:///f:/CleanNodes/GmorksNodes/character_library/constants.py):

**Texto y estructura:**
- `MAX_LABEL_LEN = 100`: largo máximo del nombre de un outfit o accesorio
- `MAX_TEXT_LEN = 20000`: largo máximo de cualquier texto del personaje
- `MAX_ENTRIES = 200`: máximo de outfits (o accesorios) por personaje

**Imágenes:**
- `MAX_IMAGE_UPLOAD = 40 MB`: tamaño máximo de una imagen subida
- `MAX_IMAGE_NAME_LEN = 150`: largo máximo del nombre de un archivo de imagen
- `THUMB_SIZE = 256`: lado máximo de las miniaturas (px)
- Extensiones aceptadas: `.png`, `.jpg`, `.jpeg`, `.webp`

**Respaldos (zip) y peticiones HTTP:**
- `MAX_JSON_SIZE = 2 MB`: tamaño máximo de un `character.json` o manifiesto
- `MAX_ZIP_ENTRIES = 2000`: máximo de archivos dentro de un zip a restaurar
- `MAX_UNCOMPRESSED_TOTAL = 600 MB`: máximo total descomprimido
- `MAX_JSON_BODY = 2 MB`: tamaño máximo de una petición JSON
- `MAX_RESTORE_BODY = 150 MB`: tamaño máximo de un zip a restaurar

### Configuración
- **`CHARACTER_LIBRARY_PATH`** (variable de entorno): permite cambiar la carpeta de la biblioteca sin tocar el código. Por defecto, la biblioteca vive en `<ComfyUI>/user/character_library`.
- Nombres de carpetas internas: `_trash` (papelera), `_old` (archivo de referencias reemplazadas).

## Cuándo abrir el código fuente

- **Quieres cambiar los límites de texto/imagen/zip**: [constants.py](file:///f:/CleanNodes/GmorksNodes/character_library/constants.py)
- **Quieres entender cómo se arma el prompt**: [character_logic.py](file:///f:/CleanNodes/GmorksNodes/character_library/character_logic.py) (funciones `build_character`, `gather_options`)
- **Quieres cambiar la estructura de `character.json`**: [library_store.py](file:///f:/CleanNodes/GmorksNodes/character_library/library_store.py) (función `load_character`) y [editor_api.py](file:///f:/CleanNodes/GmorksNodes/character_library/editor_api.py) (función `validate_payload`)
- **Quieres agregar una ruta nueva al editor web**: [editor_routes.py](file:///f:/CleanNodes/GmorksNodes/character_library/editor_routes.py) (función `register`)
- **Quieres cambiar la validación al guardar un personaje**: [editor_api.py](file:///f:/CleanNodes/GmorksNodes/character_library/editor_api.py) (funciones `_check_text`, `_check_label`, `validate_payload`)
- **Quieres entender el respaldo/restauración**: [editor_backup.py](file:///f:/CleanNodes/GmorksNodes/character_library/editor_backup.py) (funciones `create_backup_zip`, `inspect_zip`, `restore_api`)
- **Quieres migrar un CSV existente**: [migrate_csv.py](file:///f:/CleanNodes/GmorksNodes/character_library/migrate_csv.py)
- **Quieres probar que el nodo produce el mismo prompt que el workflow antiguo**: [check_against_csv.py](file:///f:/CleanNodes/GmorksNodes/character_library/check_against_csv.py)