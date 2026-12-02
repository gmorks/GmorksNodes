# Almacenamiento de la biblioteca de personajes. Solo usa la librería estándar de Python.
import hashlib  # para calcular la "huella" de los archivos (sirve para que ComfyUI sepa si algo cambió)
import json  # para leer y escribir los archivos character.json
import os  # para variables de entorno y para reemplazar archivos de forma atómica
import re  # para validar los nombres con una expresión regular
from pathlib import Path  # manera cómoda de trabajar con rutas de carpetas y archivos

try:  # cuando ComfyUI carga el paquete, los imports relativos funcionan
    from ..core import logging as log  # log unificado de la suite (prefijo [GmorksNodes])
    from ..core import paths as core_paths  # rutas relativas al paquete
    from ..core.atomic_io import write_json_atomic  # guardado atómico de JSON (se reexporta: store.write_json_atomic sigue existiendo)
except ImportError:  # cuando se corre como script suelto (pruebas, migración)
    import sys  # para poder encontrar la carpeta core/ cuando se corre como script suelto
    from pathlib import Path as _Path  # ruta de este archivo
    _root = str(_Path(__file__).resolve().parents[1])  # raíz del paquete GmorksNodes (la que contiene core/)
    if _root not in sys.path:  # si todavía no está en el path...
        sys.path.insert(0, _root)  # ...se agrega
    from core import logging as log  # log unificado de la suite
    from core import paths as core_paths  # rutas relativas al paquete
    from core.atomic_io import write_json_atomic  # guardado atómico de JSON

SUPPORTED_VERSION = 1  # versión del formato de character.json que este código entiende
CHARACTER_FILE = "character.json"  # nombre del archivo de datos dentro de la carpeta de cada personaje
REFS_DIR = "refs"  # nombre de la subcarpeta con las imágenes de referencia
REF_EXTS = (".png", ".jpg", ".jpeg", ".webp")  # extensiones aceptadas para las referencias, en orden de prioridad
SAFE_NAME_RE = re.compile(r"[\w \-]+")  # letras (con acentos y ñ), números, espacio, guion bajo y guion
WINDOWS_RESERVED = {"CON", "PRN", "AUX", "NUL"} | {f"COM{i}" for i in range(1, 10)} | {f"LPT{i}" for i in range(1, 10)}  # nombres que Windows no permite


class CharacterLibraryError(ValueError):  # error con mensaje claro para mostrarle al usuario
    pass  # no necesita nada más: solo es un tipo de error propio


def library_root() -> Path:  # devuelve la carpeta donde vive la biblioteca
    env = os.environ.get("CHARACTER_LIBRARY_PATH")  # permite cambiar la ruta sin tocar el código
    if env:  # si la variable de entorno existe...
        return Path(env).expanduser()  # ...se usa esa ruta
    try:  # si estamos dentro de ComfyUI, le preguntamos dónde está su carpeta "user"
        import folder_paths  # módulo propio de ComfyUI (no existe fuera de ComfyUI)
        base = Path(folder_paths.get_user_directory())  # carpeta "user" de ComfyUI
    except Exception:  # fuera de ComfyUI (pruebas, script de migración) o en una versión sin esa función
        base = core_paths.package_root().parents[1] / "user"  # el paquete está en ComfyUI/custom_nodes/GmorksNodes/, dos niveles arriba está ComfyUI
    return base / "character_library"  # fuera de output/ y de custom_nodes/, como quedó en la spec


def is_safe_name(name) -> bool:  # revisa que un nombre de personaje sea seguro para usarlo como carpeta
    if not isinstance(name, str):  # tiene que ser texto
        return False  # si no lo es, no es válido
    if name != name.strip() or not (1 <= len(name) <= 100):  # sin espacios al inicio o al final y con largo razonable
        return False  # si falla, no es válido
    if not SAFE_NAME_RE.fullmatch(name):  # solo letras, números, espacio, _ y - (esto bloquea "..", "/" y "\")
        return False  # si falla, no es válido
    if name.startswith("_"):  # los nombres que empiezan con _ se reservan (por ejemplo la papelera _trash)
        return False  # si empieza con _, no es válido
    return name.upper() not in WINDOWS_RESERVED  # y tampoco puede ser un nombre reservado de Windows


def character_dir(name: str) -> Path:  # devuelve la carpeta de un personaje, con validaciones
    if not is_safe_name(name):  # primero se valida el nombre
        raise CharacterLibraryError(f"Nombre de personaje no válido: {name!r}")  # error claro si no pasa
    root = library_root().resolve()  # ruta real de la biblioteca
    folder = (root / name).resolve()  # ruta real de la carpeta del personaje
    if root not in folder.parents:  # seguro extra: la carpeta tiene que quedar DENTRO de la biblioteca
        raise CharacterLibraryError(f"Ruta fuera de la biblioteca: {name!r}")  # si se sale, se rechaza
    return folder  # todo bien: se devuelve la carpeta


def character_json_path(name: str) -> Path:  # ruta del character.json de un personaje
    return character_dir(name) / CHARACTER_FILE  # carpeta del personaje + nombre del archivo


def list_characters() -> list:  # lista los personajes que existen en la biblioteca
    root = library_root()  # carpeta de la biblioteca
    if not root.is_dir():  # si la carpeta no existe todavía...
        return []  # ...no hay personajes
    names = []  # aquí se van juntando los nombres
    for entry in root.iterdir():  # se revisa cada elemento dentro de la biblioteca
        if entry.is_dir() and is_safe_name(entry.name) and (entry / CHARACTER_FILE).is_file():  # carpeta válida con su character.json
            names.append(entry.name)  # se agrega a la lista
    return sorted(names, key=str.casefold)  # orden alfabético sin distinguir mayúsculas


def load_character(name: str) -> dict:  # lee y devuelve los datos de un personaje
    path = character_json_path(name)  # ruta del archivo
    if not path.is_file():  # si el archivo no existe...
        raise CharacterLibraryError(f"No encontré el archivo del personaje '{name}': {path}")  # ...error claro
    try:  # se intenta leer el JSON
        with open(path, "r", encoding="utf-8-sig") as handle:  # utf-8-sig tolera el BOM que a veces agrega el Bloc de notas
            data = json.load(handle)  # convierte el texto JSON en un diccionario de Python
    except json.JSONDecodeError as err:  # si el JSON tiene un error de sintaxis...
        raise CharacterLibraryError(  # ...se avisa dónde está el error
            f"Error de sintaxis en {path}\n  línea {err.lineno}, columna {err.colno}: {err.msg}\n  (revisa comas, comillas y llaves)"  # mensaje con línea y columna
        ) from err  # conserva el error original por si hace falta
    except OSError as err:  # si no se pudo abrir el archivo (permisos, está bloqueado...)
        raise CharacterLibraryError(f"No pude leer {path}: {err}") from err  # error claro
    if not isinstance(data, dict):  # el archivo debe ser un objeto { ... }
        raise CharacterLibraryError(f"{path} debe contener un objeto JSON entre llaves {{ }}")  # si no, error claro
    version = data.get("config_version", SUPPORTED_VERSION)  # versión del formato (si falta, se asume la actual)
    if isinstance(version, int) and version > SUPPORTED_VERSION:  # si el archivo es de una versión más nueva...
        log.warning(f"{path} usa config_version {version} y este nodo entiende hasta {SUPPORTED_VERSION}")  # ...solo se avisa
    return data  # se devuelven los datos


def list_refs(name: str) -> dict:  # devuelve las referencias de un personaje como {nombre sin extensión: ruta}
    folder = character_dir(name) / REFS_DIR  # carpeta refs/ del personaje
    if not folder.is_dir():  # si no existe...
        return {}  # ...no hay referencias
    files = sorted(folder.iterdir(), key=lambda p: p.name.casefold())  # archivos en orden alfabético
    found = {}  # aquí se juntan las referencias
    for ext in REF_EXTS:  # se recorre por prioridad de extensión (png primero)
        for file in files:  # se revisa cada archivo
            if file.is_file() and file.suffix.lower() == ext and file.stem not in found:  # imagen válida cuyo nombre aún no se usó
                found[file.stem] = file  # se guarda con el nombre sin extensión (face.png -> "face")
    return dict(sorted(found.items(), key=lambda item: item[0].casefold()))  # ordenado alfabéticamente


def library_fingerprint() -> str:  # "huella" de toda la biblioteca: cambia si editas un JSON o una referencia
    root = library_root()  # carpeta de la biblioteca
    if not root.is_dir():  # si no existe...
        return "sin-biblioteca"  # ...se devuelve un valor fijo
    digest = hashlib.sha1()  # objeto que va acumulando la huella
    for name in list_characters():  # para cada personaje...
        files = [character_json_path(name)] + list(list_refs(name).values())  # ...su JSON y todas sus referencias
        for file in files:  # se revisa cada archivo
            try:  # puede fallar si el archivo se borra justo en ese momento
                stat = file.stat()  # fecha de modificación y tamaño
            except OSError:  # si falla...
                continue  # ...se ignora ese archivo
            digest.update(f"{file}|{stat.st_mtime_ns}|{stat.st_size}\n".encode("utf-8"))  # se suma a la huella
    return digest.hexdigest()  # la huella final, como texto
