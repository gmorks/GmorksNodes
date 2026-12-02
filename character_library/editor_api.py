# Lógica del editor: lee y guarda personajes con revisión, validación y respaldo. No depende de aiohttp (así se puede probar sola).
import hashlib  # para calcular la "revisión" (huella) del contenido de un archivo
import json  # para leer los character.json
import threading  # para que dos guardados del mismo personaje no se pisen entre sí

try:  # cuando ComfyUI carga el paquete, los imports relativos funcionan
    from . import character_logic as logic  # nombres especiales del nodo (como "(default)")
    from . import library_store as store  # almacenamiento de la biblioteca
    from . import constants  # límites compartidos
except ImportError:  # cuando se corre como script suelto (pruebas)
    import character_logic as logic  # nombres especiales del nodo
    import library_store as store  # almacenamiento de la biblioteca
    import constants  # límites compartidos

IDENTITY_FIELDS = ("trigger", "face", "hair_style", "hair_color", "body_type", "expression", "negative")  # campos de texto de la pestaña Identidad
RESERVED = {  # nombres que el dropdown del nodo usa para opciones especiales
    "outfit": [logic.DEFAULT_OUTFIT],  # "(default)" no puede ser el nombre de un outfit
    "accessory": [logic.NO_ACCESSORY, logic.ALL_ACCESSORIES],  # "ninguno" y "todos" no pueden ser nombres de accesorio
}  # fin de los reservados
KIND_LABEL = {"outfit": "outfit", "accessory": "accesorio"}  # cómo se llama cada tipo en los mensajes


class EditorError(Exception):  # error con código HTTP y mensaje claro para mostrar en el editor
    def __init__(self, status: int, message: str, extra: dict = None):  # se crea con código, mensaje y datos extra opcionales
        super().__init__(message)  # guarda el mensaje en el error
        self.status = status  # código HTTP (400, 404, 409...)
        self.message = message  # mensaje para el usuario
        self.extra = extra or {}  # datos extra que se mandan junto con el error


def revision_of(raw: bytes) -> str:  # huella corta del contenido de un archivo
    return hashlib.sha1(raw).hexdigest()[:16]  # cambia si cambia cualquier letra del archivo


def _read(name: str):  # lee un personaje: devuelve (ruta, bytes, datos)
    try:  # el nombre se valida antes de tocar el disco
        path = store.character_json_path(name)  # ruta del character.json (lanza error si el nombre no es seguro)
    except store.CharacterLibraryError as err:  # si el nombre no es válido...
        raise EditorError(400, str(err)) from err  # ...se responde con un 400
    if not path.is_file():  # si el archivo no existe...
        raise EditorError(404, f"No existe el personaje '{name}'.")  # ...404
    try:  # se intenta leer
        raw = path.read_bytes()  # contenido del archivo tal cual
    except OSError as err:  # si no se pudo leer (bloqueado, permisos...)
        raise EditorError(500, f"No pude leer {path}: {err}") from err  # error del servidor
    try:  # se intenta interpretar como JSON
        data = json.loads(raw.decode("utf-8-sig"))  # utf-8-sig tolera el BOM del Bloc de notas
    except (UnicodeDecodeError, json.JSONDecodeError) as err:  # si el JSON está roto...
        raise EditorError(422, f"{path} tiene un error de sintaxis. Corrígelo a mano antes de editarlo aquí: {err}") from err  # 422 con explicación
    if not isinstance(data, dict):  # el archivo debe ser un objeto { ... }
        raise EditorError(422, f"{path} debe contener un objeto JSON entre llaves.")  # 422
    return path, raw, data  # todo bien


def list_api() -> dict:  # respuesta de "lista de personajes"
    names = store.list_characters()  # personajes de la biblioteca
    missing = {}  # qué referencias de identidad (face, body, uniform) le faltan a cada personaje
    for name in names:  # para cada personaje...
        try:  # un problema con uno no debe romper la lista
            lacking = logic.missing_required_refs(name)  # las que no encuentra
        except Exception:  # si algo falla...
            lacking = []  # ...no se marca nada
        if lacking:  # si le falta alguna...
            missing[name] = lacking  # ...se anota
    return {"characters": names, "reserved": RESERVED, "missing_refs": missing}  # nombres, reservados y huecos de referencias


def get_api(name: str) -> dict:  # respuesta de "leer un personaje"
    _path, raw, data = _read(name)  # se lee (puede lanzar EditorError)
    return {"name": name, "data": data, "revision": revision_of(raw), "reserved": RESERVED}  # datos y revisión actual


def _check_text(value, label: str) -> str:  # valida un texto y le quita espacios en los bordes
    if value is None:  # un valor vacío (null)...
        return ""  # ...cuenta como texto vacío
    if not isinstance(value, str):  # si no es texto...
        raise EditorError(400, f"'{label}' debe ser texto.")  # ...error claro
    if len(value) > constants.MAX_TEXT_LEN:  # si es demasiado largo...
        raise EditorError(400, f"'{label}' es demasiado largo (máximo {constants.MAX_TEXT_LEN} caracteres).")  # ...error claro
    return value.strip()  # texto sin espacios ni saltos de línea sobrantes en los bordes


def _check_label(name, kind: str) -> str:  # valida el nombre de un outfit o de un accesorio
    word = KIND_LABEL[kind]  # "outfit" o "accesorio" para los mensajes
    if not isinstance(name, str) or not name or name != name.strip():  # no vacío y sin espacios en los bordes
        raise EditorError(400, f"Nombre de {word} no válido: {name!r} (no puede estar vacío ni empezar o terminar con espacios).")  # error claro
    if len(name) > constants.MAX_LABEL_LEN:  # largo máximo
        raise EditorError(400, f"El nombre del {word} '{name[:20]}…' es demasiado largo (máximo {constants.MAX_LABEL_LEN}).")  # error claro
    if any(ord(ch) < 32 for ch in name):  # sin caracteres de control (saltos de línea, tabuladores...)
        raise EditorError(400, f"El nombre del {word} tiene caracteres no permitidos.")  # error claro
    if name in RESERVED[kind]:  # no puede chocar con las opciones especiales del dropdown
        raise EditorError(400, f"'{name}' es un nombre reservado del nodo; usa otro para el {word}.")  # error claro
    return name  # nombre válido


def _clean_outfits(outfits) -> dict:  # valida y limpia el diccionario de outfits
    if not isinstance(outfits, dict) or len(outfits) > constants.MAX_ENTRIES:  # debe ser un diccionario de tamaño razonable
        raise EditorError(400, f"'outfits' debe ser una lista de outfits (máximo {constants.MAX_ENTRIES}).")  # error claro
    cleaned = {}  # aquí se juntan los outfits ya limpios
    for name, entry in outfits.items():  # para cada outfit...
        _check_label(name, "outfit")  # ...se valida su nombre
        if isinstance(entry, str):  # si vino como texto simple...
            entry = {"text": entry}  # ...se convierte en un outfit de texto libre
        if not isinstance(entry, dict):  # si no es un diccionario...
            raise EditorError(400, f"El outfit '{name}' tiene un formato no válido.")  # ...error claro
        item = dict(entry)  # copia (conserva las claves desconocidas que hayas agregado a mano)
        for part in ("upper", "lower", "text"):  # las tres partes conocidas
            if part in item:  # si la parte viene...
                item[part] = _check_text(item[part], f"{name}.{part}")  # ...se valida
                if item[part] == "":  # si quedó vacía...
                    del item[part]  # ...se quita para mantener el JSON limpio
        cleaned[name] = item  # se guarda el outfit limpio
    return cleaned  # diccionario limpio


def _clean_accessories(accessories) -> dict:  # valida y limpia el diccionario de accesorios
    if not isinstance(accessories, dict) or len(accessories) > constants.MAX_ENTRIES:  # debe ser un diccionario de tamaño razonable
        raise EditorError(400, f"'accessories' debe ser una lista de accesorios (máximo {constants.MAX_ENTRIES}).")  # error claro
    cleaned = {}  # aquí se juntan los accesorios ya limpios
    for name, entry in accessories.items():  # para cada accesorio...
        _check_label(name, "accessory")  # ...se valida su nombre
        if isinstance(entry, dict):  # si vino como {"text": "..."}...
            item = dict(entry)  # ...se copia (conserva claves desconocidas)
            item["text"] = _check_text(item.get("text"), f"{name}.text")  # ...y se valida su texto
            cleaned[name] = item  # se guarda
        else:  # lo normal: el accesorio es un texto
            cleaned[name] = _check_text(entry, name)  # se valida y se guarda
    return cleaned  # diccionario limpio


def validate_payload(payload) -> dict:  # valida lo que manda el editor y devuelve solo los campos conocidos, limpios
    if not isinstance(payload, dict):  # debe ser un objeto
        raise EditorError(400, "Los datos del personaje deben ser un objeto JSON.")  # error claro
    cleaned = {}  # aquí se juntan los campos ya limpios
    for field in IDENTITY_FIELDS:  # campos de texto simples
        if field in payload:  # si el editor los mandó...
            cleaned[field] = _check_text(payload[field], field)  # ...se validan
    if "default_outfit" in payload:  # outfit por defecto
        cleaned["default_outfit"] = _check_text(payload["default_outfit"], "default_outfit")  # se valida como texto
    if "outfits" in payload:  # outfits
        cleaned["outfits"] = _clean_outfits(payload["outfits"])  # se validan y limpian
    if "accessories" in payload:  # accesorios
        cleaned["accessories"] = _clean_accessories(payload["accessories"])  # se validan y limpian
    return cleaned  # solo campos conocidos; todo lo demás se conserva del archivo en disco


_locks = {}  # un candado por personaje
_locks_guard = threading.Lock()  # protege el diccionario de candados


def _lock_for(name: str) -> threading.Lock:  # devuelve el candado de un personaje (lo crea si no existe)
    with _locks_guard:  # mientras se consulta el diccionario nadie más lo toca
        return _locks.setdefault(name, threading.Lock())  # el candado de ese personaje


def save_api(name: str, payload, base_revision) -> dict:  # guarda un personaje; falla si el archivo cambió desde que lo abriste
    with _lock_for(name):  # solo un guardado a la vez por personaje
        path, raw, current = _read(name)  # se lee el estado actual del disco
        current_revision = revision_of(raw)  # su revisión actual
        if base_revision != current_revision:  # si cambió desde que abriste el editor (por ejemplo lo editaste a mano)...
            raise EditorError(  # ...no se pisa: se avisa
                409,  # código de conflicto
                "El archivo cambió en disco desde que lo abriste (¿lo editaste a mano?). Recarga para ver la versión actual; tus cambios sin guardar se perderían.",  # mensaje claro
                {"revision": current_revision},  # y se manda la revisión actual
            )  # fin del error
        cleaned = validate_payload(payload)  # se validan los datos nuevos
        merged = dict(current)  # se parte de lo que hay en disco (así se conservan campos desconocidos)
        merged.update(cleaned)  # y se reemplazan solo los campos conocidos que mandó el editor
        default = merged.get("default_outfit")  # outfit por defecto resultante
        outfits = merged.get("outfits") if isinstance(merged.get("outfits"), dict) else {}  # outfits resultantes
        if isinstance(default, str) and default and default not in outfits:  # si apunta a un outfit que no existe...
            raise EditorError(400, f"El outfit por defecto '{default}' no existe en la lista de outfits.")  # ...error claro
        try:  # se escribe en disco
            path.with_name(path.name + ".bak").write_bytes(raw)  # copia de respaldo de la versión anterior (character.json.bak)
            store.write_json_atomic(path, merged)  # se guarda el nuevo JSON de forma atómica
            new_raw = path.read_bytes()  # se lee lo que quedó escrito
        except OSError as err:  # si falló la escritura (archivo bloqueado, disco lleno...)
            raise EditorError(500, f"No pude guardar {path}: {err}") from err  # error claro
        return {"name": name, "data": merged, "revision": revision_of(new_raw)}  # datos finales y nueva revisión
