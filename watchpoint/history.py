"""Historial de imágenes de Watch Point (Etapa W3).

Guarda en disco las imágenes que recibe el nodo para poder verlas de nuevo en el
visor web. Decisiones (acordadas con el usuario):

  - POR SESIÓN: cada vez que arranca ComfyUI se crea una carpeta nueva y se borran
    las carpetas de sesiones anteriores. El historial no sobrevive a un reinicio.
  - Se guardan TODAS las imágenes de un lote.
  - Cada PNG lleva el workflow incrustado (igual que el nodo Preview Image de
    Discord), así se puede arrastrar a ComfyUI. Respeta `--disable-metadata`.

Carpeta: GmorksNodes/data/watchpoint_history/s-AAAAMMDD-HHMMSS-<pid>/
Solo se borran carpetas con ESE nombre, nunca otra cosa que haya en data/.

Este módulo no sabe nada de servidores web: lo usan el nodo (escribe) y
`web_bridge.py` (lee y borra). Todo está protegido con un candado porque lo tocan
varios hilos (el workflow escribe; el servidor lee).
"""

import itertools  # contador que nunca repite números
import json  # para incrustar prompt y workflow en el PNG
import os  # pid del proceso y borrado de archivos
import re  # para reconocer solo las carpetas de sesión propias
import secrets  # ficha aleatoria de esta sesión (hace únicos los ids)
import shutil  # borrar carpetas de sesiones viejas
import threading  # candado compartido entre hilos
import time  # sellos de tiempo
from pathlib import Path  # rutas cómodas

import numpy as np  # para convertir el tensor de ComfyUI a imagen
from PIL import Image  # guardar PNG y crear miniaturas
from PIL.PngImagePlugin import PngInfo  # metadatos dentro del PNG

from ..core import paths as core_paths  # carpeta data/ de la suite
from .logger import wp_logger  # log estructurado de Watch Point

COMPONENT = "History"  # nombre que aparece en el log

# ---------------------------------------------------------------------------
# Límites de seguridad DENTRO de una sesión (puedes editar estos números).
# Aunque el historial se limpia al reiniciar, una sesión larga (por ejemplo una
# noche de generación) no debe llenar el disco. Al pasarse, se borran las más viejas.
# ---------------------------------------------------------------------------
MAX_ITEMS = 300  # máximo de imágenes guardadas a la vez
MAX_BYTES = 3 * 1024 ** 3  # máximo de espacio en disco (3 GB)
THUMB_SIZE = 320  # lado mayor de las miniaturas, en píxeles
THUMB_QUALITY = 80  # calidad WebP de las miniaturas
MAX_TEXT_CHARS = 50000  # recorte del texto de opt_signal_text por imagen
PNG_COMPRESS = 4  # nivel de compresión PNG (igual que antes en Watch Point)

ROOT_NAME = "watchpoint_history"  # carpeta raíz dentro de data/
_SESSION_RE = re.compile(r"^s-\d{8}-\d{6}-(\d+)$")  # forma exacta de una carpeta de sesión

_lock = threading.RLock()  # candado (reentrante: una función puede llamar a otra)
_counter = itertools.count(1)  # numera las imágenes: 1, 2, 3...
_session_dir = None  # carpeta de esta sesión (None hasta que se inicializa)
_token = ""  # ficha aleatoria de esta sesión
_entries = {}  # id -> datos de la imagen (el diccionario conserva el orden de llegada)
_total_bytes = 0  # espacio que ocupa todo lo guardado
_pending = []  # archivos que no se pudieron borrar (abiertos por el navegador); se reintentan


# ---------------------------------------------------------------------------
# Inicio de sesión y limpieza de sesiones anteriores
# ---------------------------------------------------------------------------
def _pid_alive(pid, folder):  # ¿sigue vivo el proceso dueño de esa carpeta? (por si hay dos ComfyUI a la vez)
    try:  # psutil viene con ComfyUI
        import psutil  # consulta de procesos
        return bool(psutil.pid_exists(pid))  # True si el proceso existe
    except Exception:  # si psutil no está...
        try:  # ...se usa la antigüedad de la carpeta como pista
            return (time.time() - folder.stat().st_mtime) < 24 * 3600  # menos de 24 h = se asume viva
        except OSError:  # si ni eso se puede leer...
            return True  # ...ante la duda NO se borra


def _cleanup_old_sessions(root):  # borra las carpetas de sesiones anteriores
    removed = 0  # cuántas se borraron
    for child in root.iterdir():  # por cada cosa dentro de la carpeta raíz...
        match = _SESSION_RE.match(child.name)  # ...¿tiene el nombre de una sesión nuestra?
        if not match or not child.is_dir():  # si no, no se toca JAMÁS
            continue  # siguiente
        pid = int(match.group(1))  # proceso que la creó
        if pid == os.getpid() or _pid_alive(pid, child):  # si es de este proceso o de otro ComfyUI vivo...
            continue  # ...se respeta
        shutil.rmtree(child, ignore_errors=True)  # sesión muerta: se borra completa
        removed += 1  # se cuenta
    if removed:  # si se limpió algo...
        wp_logger.info(f"Historial: se borraron {removed} sesión(es) anterior(es).", COMPONENT)  # aviso


def init():  # prepara la sesión actual (se llama al arrancar ComfyUI; es seguro llamarla varias veces)
    global _session_dir, _token  # se van a asignar
    with _lock:  # bloqueo
        if _session_dir is not None:  # si ya está lista...
            return _session_dir  # ...se devuelve
        root = core_paths.data_dir() / ROOT_NAME  # data/watchpoint_history
        root.mkdir(parents=True, exist_ok=True)  # se crea si no existe
        try:  # limpiar lo viejo nunca debe impedir arrancar
            _cleanup_old_sessions(root)  # borra sesiones anteriores
        except Exception as err:  # si algo falla...
            wp_logger.error(f"No pude limpiar sesiones anteriores: {err}", COMPONENT)  # ...se anota
        folder = root / (time.strftime("s-%Y%m%d-%H%M%S-") + str(os.getpid()))  # carpeta de ESTA sesión
        folder.mkdir(parents=True, exist_ok=True)  # se crea
        _session_dir = folder  # se recuerda
        _token = secrets.token_hex(3)  # ficha aleatoria (evita que el navegador reutilice una URL vieja)
        return folder  # lista


# ---------------------------------------------------------------------------
# Guardado de imágenes
# ---------------------------------------------------------------------------
def _metadata_disabled():  # ¿ComfyUI se arrancó con --disable-metadata?
    try:  # solo existe dentro de ComfyUI
        from comfy.cli_args import args  # argumentos de arranque de ComfyUI
        return bool(getattr(args, "disable_metadata", False))  # respetar la opción
    except Exception:  # fuera de ComfyUI...
        return False  # ...se guardan metadatos


def _build_pnginfo(prompt, extra_pnginfo):  # arma los metadatos del PNG (mismo patrón que el nodo de Discord)
    if _metadata_disabled():  # si el usuario los desactivó...
        return None  # ...PNG limpio
    info = PngInfo()  # contenedor de metadatos
    if prompt is not None:  # el grafo en formato API
        info.add_text("prompt", json.dumps(prompt))  # se incrusta
    if extra_pnginfo is not None:  # el workflow del editor y otros datos
        for key in extra_pnginfo:  # por cada uno (normalmente "workflow")...
            info.add_text(key, json.dumps(extra_pnginfo[key]))  # ...se incrusta
    return info  # listo


def _to_pil(tensor):  # convierte un tensor de ComfyUI [alto, ancho, canales] a imagen PIL
    array = np.clip(255.0 * tensor.cpu().numpy(), 0, 255).astype(np.uint8)  # de 0-1 a 0-255
    if array.ndim == 3 and array.shape[2] == 1:  # si trae un solo canal...
        array = array[:, :, 0]  # ...se aplana (escala de grises)
    return Image.fromarray(array)  # imagen PIL


def _clean_text(text):  # convierte opt_signal_text a un string acotado
    if text is None:  # si no hay texto...
        return ""  # ...vacío
    if isinstance(text, (list, tuple)):  # si llegaron varios...
        text = "\n".join(str(t) for t in text)  # ...se unen por líneas
    return str(text)[:MAX_TEXT_CHARS]  # se recorta por si es enorme


def _public(entry):  # versión de una entrada que puede salir al navegador (sin rutas ni texto)
    return {k: v for k, v in entry.items() if not k.startswith("_")}  # solo campos sin guion bajo


def _remove_files(paths):  # borra archivos; los que están en uso se reintentan luego (Windows)
    for p in paths:  # por cada archivo...
        if not p:  # (puede venir vacío)
            continue  # siguiente
        try:  # se intenta borrar
            os.remove(p)  # borrado
        except FileNotFoundError:  # ya no existía...
            pass  # ...perfecto
        except OSError:  # está abierto por el navegador u otra cosa...
            _pending.append(p)  # ...se reintenta más tarde


def _retry_pending():  # reintenta los borrados pendientes
    if not _pending:  # si no hay...
        return  # ...nada
    todo = list(_pending)  # copia
    _pending.clear()  # se vacía la lista
    _remove_files(todo)  # los que sigan fallando vuelven a la lista


def _drop(entry_id):  # quita una entrada del índice y borra sus archivos (llamar con el candado tomado)
    global _total_bytes  # se va a modificar
    entry = _entries.pop(entry_id, None)  # se saca del índice
    if entry is None:  # si no existía...
        return False  # ...nada que hacer
    _total_bytes -= entry["bytes"] + entry.get("_thumb_bytes", 0)  # se libera su espacio
    _remove_files([entry["_path"], entry.get("_thumb")])  # se borran imagen y miniatura
    return True  # se quitó


def _enforce_limits(protected):  # si se pasó de cantidad o espacio, borra las más viejas (menos las protegidas)
    removed = []  # ids que se borraron
    for entry_id in list(_entries):  # de la más vieja a la más nueva...
        if len(_entries) <= MAX_ITEMS and _total_bytes <= MAX_BYTES:  # si ya se cumple el límite...
            break  # ...se termina
        if entry_id in protected:  # las recién llegadas no se tocan
            continue  # siguiente
        if _drop(entry_id):  # se borra
            removed.append(entry_id)  # y se anota
    return removed  # ids borrados


def add_batch(images, node_id=None, text=None, prompt=None, extra_pnginfo=None):
    """Guarda todas las imágenes de un lote. Devuelve (agregadas, borradas, error).

    `agregadas` son diccionarios públicos; `borradas` son ids que salieron por los
    límites; `error` es un texto si algo falló a la mitad (lo ya guardado se conserva).
    """
    global _total_bytes  # se va a modificar al registrar las imágenes
    folder = init()  # carpeta de la sesión
    pnginfo = _build_pnginfo(prompt, extra_pnginfo)  # metadatos (o None)
    shared_text = _clean_text(text)  # un solo string para todo el lote
    stamp = int(time.time() * 1000)  # hora de recepción (igual para todo el lote)
    count = len(images)  # tamaño del lote
    created = []  # entradas ya guardadas
    error = None  # texto de error si algo falla
    try:  # si falla una imagen, las anteriores se conservan
        for index, tensor in enumerate(images):  # por cada imagen del lote...
            number = next(_counter)  # número único
            image = _to_pil(tensor)  # tensor -> PIL
            path = folder / f"{number:06d}.png"  # archivo dentro de la sesión
            image.save(path, pnginfo=pnginfo, compress_level=PNG_COMPRESS)  # guardado con workflow
            created.append({  # datos de la imagen
                "id": f"{_token}-{number}",  # id único (ficha de sesión + número)
                "ts": stamp,  # hora de recepción en milisegundos
                "node_id": None if node_id is None else str(node_id),  # nodo que la mandó
                "idx": index,  # posición dentro del lote (0, 1, 2...)
                "count": count,  # tamaño del lote
                "w": image.width,  # ancho
                "h": image.height,  # alto
                "bytes": path.stat().st_size,  # peso en disco
                "has_text": bool(shared_text),  # ¿tiene texto asociado?
                "discord": "",  # resultado del envío a Discord: "", "sent" o "failed" (W4)
                "discord_detail": "",  # explicación corta del resultado
                "_text": shared_text,  # el texto (no sale en la lista; se pide aparte)
                "_path": str(path),  # ruta interna (nunca sale al navegador)
                "_thumb": None,  # miniatura (se genera cuando alguien la pide)
            })  # fin de la entrada
    except Exception as err:  # si algo falla a la mitad...
        error = str(err)  # ...se anota el motivo
    removed = []  # ids borrados por límite
    with _lock:  # bloqueo para tocar el índice
        _retry_pending()  # primero, borrados que quedaron pendientes
        for entry in created:  # se registran las que sí se guardaron
            _entries[entry["id"]] = entry  # al índice
            _total_bytes += entry["bytes"]  # al contador de espacio
        removed = _enforce_limits({e["id"] for e in created})  # se aplican los límites
    return [_public(e) for e in created], removed, error  # resultado


# ---------------------------------------------------------------------------
# Consultas (las usa el servidor web)
# ---------------------------------------------------------------------------
def list_public():  # todas las imágenes, de la más vieja a la más nueva
    with _lock:  # bloqueo
        return [_public(e) for e in _entries.values()]  # copia pública


def get_path(entry_id):  # ruta de la imagen completa (o None si el id no existe)
    with _lock:  # bloqueo
        entry = _entries.get(entry_id) if isinstance(entry_id, str) else None  # SOLO se buscan ids del índice
        return entry["_path"] if entry else None  # nunca se arma una ruta con lo que manda el navegador


def get_text(entry_id):  # texto asociado a la imagen (o None si no existe)
    with _lock:  # bloqueo
        entry = _entries.get(entry_id) if isinstance(entry_id, str) else None  # búsqueda segura
        return entry["_text"] if entry else None  # el texto


def ensure_thumb(entry_id):  # devuelve la miniatura, generándola la primera vez (llamar desde un hilo aparte)
    global _total_bytes  # se va a modificar
    with _lock:  # bloqueo
        entry = _entries.get(entry_id) if isinstance(entry_id, str) else None  # búsqueda segura
        if entry is None:  # si no existe...
            return None  # ...nada
        if entry["_thumb"] and os.path.isfile(entry["_thumb"]):  # si ya estaba hecha...
            return entry["_thumb"]  # ...se devuelve
        source = Path(entry["_path"])  # imagen original
    thumb = source.with_name(source.stem + ".thumb.webp")  # nombre de la miniatura
    try:  # se genera FUERA del candado (puede tardar con imágenes grandes)
        with Image.open(source) as image:  # se abre el original
            image.thumbnail((THUMB_SIZE, THUMB_SIZE))  # se reduce conservando proporción
            image.save(thumb, "WEBP", quality=THUMB_QUALITY)  # se guarda
        size = thumb.stat().st_size  # peso de la miniatura
    except Exception as err:  # si algo falla...
        wp_logger.warning(f"No pude crear la miniatura: {err}", COMPONENT)  # ...se anota
        return None  # ...y no hay miniatura
    with _lock:  # bloqueo para registrarla
        if entry_id in _entries:  # si la imagen sigue existiendo...
            _entries[entry_id]["_thumb"] = str(thumb)  # ...se registra
            _entries[entry_id]["_thumb_bytes"] = size  # ...con su peso
            _total_bytes += size  # ...y se cuenta
            return str(thumb)  # lista
    _remove_files([str(thumb)])  # la imagen se borró mientras tanto: se limpia
    return None  # sin miniatura


def delete(ids):  # borra imágenes por id; devuelve los ids que realmente se borraron
    removed = []  # resultado
    with _lock:  # bloqueo
        _retry_pending()  # borrados pendientes primero
        for entry_id in ids:  # por cada id pedido...
            if isinstance(entry_id, str) and _drop(entry_id):  # ...solo si es texto y existe en el índice
                removed.append(entry_id)  # se anota
    return removed  # lista de borrados


def mark_discord(entry_id, state, detail=""):  # recuerda si una imagen se envió a Discord (para mostrarlo aunque se recargue la página)
    with _lock:  # bloqueo
        entry = _entries.get(entry_id) if isinstance(entry_id, str) else None  # búsqueda segura
        if entry is None:  # si ya no existe...
            return False  # ...nada que marcar
        entry["discord"] = state if state in ("sent", "failed") else ""  # solo estados válidos
        entry["discord_detail"] = str(detail)[:300]  # explicación recortada
        return True  # marcada


def info():  # datos para /state (depuración)
    with _lock:  # bloqueo
        return {  # resumen
            "count": len(_entries),  # cuántas imágenes
            "bytes": _total_bytes,  # espacio usado
            "session": _session_dir.name if _session_dir else None,  # carpeta de la sesión
            "max_items": MAX_ITEMS,  # límite de cantidad
            "max_bytes": MAX_BYTES,  # límite de espacio
        }
