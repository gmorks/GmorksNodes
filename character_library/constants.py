"""Límites y nombres compartidos del subpaquete Character Library.

Antes estos valores estaban repartidos (y a veces duplicados) entre
`editor_api`, `editor_refs`, `editor_backup`, `editor_characters` y
`editor_routes`. Centralizarlos evita que se desincronicen.

Solo usa la librería estándar.
"""

# --- Nombres de carpetas internas -------------------------------------------------
TRASH_DIR = "_trash"  # carpeta de la papelera dentro de la biblioteca (empieza con _)
OLD_DIR = "_old"  # subcarpeta de refs/ donde se archivan las imágenes reemplazadas

# --- Límites de texto y estructura de un personaje -------------------------------
MAX_LABEL_LEN = 100  # largo máximo del nombre de un outfit o accesorio
MAX_TEXT_LEN = 20000  # largo máximo de cualquier texto del personaje
MAX_ENTRIES = 200  # máximo de outfits (o de accesorios) por personaje

# --- Límites de imágenes ---------------------------------------------------------
MAX_IMAGE_UPLOAD = 40_000_000  # tamaño máximo de una imagen subida (40 MB)
MAX_IMAGE_NAME_LEN = 150  # largo máximo del nombre de un archivo de imagen
THUMB_SIZE = 256  # lado máximo de las miniaturas, en píxeles
BAD_FILENAME_CHARS = set('<>:"/\\|?*')  # caracteres que Windows no permite en nombres de archivo

# --- Límites de respaldo (zip) y de las peticiones HTTP --------------------------
MAX_JSON_SIZE = 2_000_000  # tamaño máximo de un character.json o de un manifiesto (2 MB)
MAX_ZIP_ENTRIES = 2000  # máximo de archivos dentro de un zip a restaurar
MAX_UNCOMPRESSED_TOTAL = 600_000_000  # máximo total descomprimido (600 MB)
MAX_JSON_BODY = 2_000_000  # tamaño máximo de una petición JSON (2 MB)
MAX_RESTORE_BODY = 150_000_000  # tamaño máximo de un zip a restaurar (150 MB)
