"""Escritura atómica y lectura tolerante de JSON para la suite GmorksNodes.

Escribir primero en un archivo temporal y luego reemplazar con `os.replace`
evita dejar un JSON a medias si el proceso se corta justo al guardar. La lectura
con `utf-8-sig` tolera el BOM que a veces agregan los editores de texto.

Solo usa la librería estándar.
"""
import json  # para leer y escribir JSON
import os  # para el descriptor del temporal y el reemplazo atómico
import tempfile  # para crear el archivo temporal en la misma carpeta
import time  # para el sello de fecha y hora
from pathlib import Path  # rutas de archivos y carpetas


def read_json(path, default=None):
    """Lee un JSON (tolerando el BOM) y devuelve su contenido.

    Argumentos:
        path: ruta del archivo a leer.
        default: si se indica, se devuelve este valor cuando el archivo no existe
            o no es un JSON válido (en vez de lanzar el error).

    Devuelve:
        El contenido del JSON; o `default` si algo falla y se indicó `default`.
    """
    try:  # se intenta leer
        with open(path, "r", encoding="utf-8-sig") as handle:  # utf-8-sig tolera el BOM
            return json.load(handle)  # contenido interpretado
    except FileNotFoundError:  # el archivo no existe
        if default is not None:  # si hay valor por defecto...
            return default  # ...se usa
        raise  # si no, se propaga el error
    except (OSError, json.JSONDecodeError):  # no se pudo leer o el JSON está roto
        if default is not None:  # si hay valor por defecto...
            return default  # ...se usa
        raise  # si no, se propaga el error


def write_json_atomic(path, data, indent: int = 2) -> None:
    """Guarda `data` como JSON en `path` de forma atómica.

    Escribe en un archivo temporal dentro de la misma carpeta y luego lo mueve
    sobre el destino con `os.replace`, de modo que el archivo nunca queda a
    medias. Crea la carpeta destino si no existe.

    Argumentos:
        path: ruta del archivo JSON a escribir.
        data: contenido a guardar (debe ser serializable a JSON).
        indent: sangría de la salida (por defecto 2).
    """
    path = Path(path)  # se asegura de que sea una ruta
    path.parent.mkdir(parents=True, exist_ok=True)  # crea la carpeta si no existe
    fd, tmp_name = tempfile.mkstemp(dir=path.parent, prefix=path.name + ".", suffix=".tmp")  # archivo temporal en la misma carpeta
    try:  # si algo falla, hay que limpiar el temporal
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:  # abre el temporal para escribir
            json.dump(data, handle, ensure_ascii=False, indent=indent)  # escribe el JSON legible y con acentos reales
            handle.write("\n")  # salto de línea final
        os.replace(tmp_name, path)  # reemplaza el archivo original de un solo golpe
    except BaseException:  # si hubo cualquier error...
        if os.path.exists(tmp_name):  # ...y el temporal quedó ahí...
            os.remove(tmp_name)  # ...se borra
        raise  # y se vuelve a lanzar el error


def timestamp() -> str:
    """Sello de fecha y hora (YYYYMMDD-HHMMSS) para nombres de papelera o archivo."""
    return time.strftime("%Y%m%d-%H%M%S")  # por ejemplo 20261125-145400


def unique_stamped_path(folder, stem: str, suffix: str = "") -> Path:
    """Devuelve una ruta libre dentro de `folder` con el patrón `stem__estampa[_n]suffix`.

    Sirve para no pisar nada al mover carpetas a la papelera o al archivar
    imágenes. No crea la carpeta; de eso se encarga quien llama.

    Argumentos:
        folder: carpeta destino donde debe quedar libre el nombre.
        stem: parte base del nombre (por ejemplo el nombre del personaje).
        suffix: extensión o sufijo final (por ejemplo ".png"); por defecto vacío.

    Devuelve:
        Una ruta que todavía no existe.
    """
    folder = Path(folder)  # se asegura de que sea una ruta
    stamp = timestamp()  # fecha y hora actuales
    target = folder / f"{stem}__{stamp}{suffix}"  # primer intento
    counter = 1  # contador por si hay dos en el mismo segundo
    while target.exists():  # mientras el destino ya exista...
        target = folder / f"{stem}__{stamp}_{counter}{suffix}"  # ...se prueba con otro número
        counter += 1  # siguiente número
    return target  # ruta libre
