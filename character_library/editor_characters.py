# Gestión de personajes desde el editor: crear, duplicar, enviar a la papelera y copiar un outfit o accesorio a todos.
import copy  # para copiar datos sin que se comparta memoria entre copias
import shutil  # para mover carpetas completas a la papelera

try:  # cuando ComfyUI carga el paquete, los imports relativos funcionan
    from . import editor_api as api  # lectura, validación y candados del editor
    from . import library_store as store  # almacenamiento de la biblioteca
    from . import constants  # límites y nombres compartidos
    from ..core.atomic_io import unique_stamped_path  # nombre libre con fecha y hora
except ImportError:  # cuando se corre como script suelto (pruebas)
    import editor_api as api  # lectura, validación y candados del editor
    import library_store as store  # almacenamiento de la biblioteca
    import constants  # límites y nombres compartidos
    import sys  # para poder encontrar la carpeta core/ cuando se corre como script suelto
    from pathlib import Path as _Path  # ruta de este archivo
    _root = str(_Path(__file__).resolve().parents[1])  # raíz del paquete GmorksNodes (la que contiene core/)
    if _root not in sys.path:  # si todavía no está en el path...
        sys.path.insert(0, _root)  # ...se agrega
    from core.atomic_io import unique_stamped_path  # nombre libre con fecha y hora


def _check_new_name(name) -> None:  # valida el nombre de un personaje nuevo
    if not store.is_safe_name(name):  # debe ser un nombre seguro para usarlo como carpeta
        raise api.EditorError(400, f"Nombre de personaje no válido: {name!r}. Usa letras (con acentos), números, espacios, _ y -; sin empezar con _.")  # error claro
    root = store.library_root()  # carpeta de la biblioteca
    if root.is_dir():  # si ya existe...
        for entry in root.iterdir():  # ...se revisa todo lo que hay dentro
            if entry.name.casefold() == name.casefold():  # Windows no distingue mayúsculas, así que "ana" chocaría con "Ana"
                raise api.EditorError(409, f"Ya existe una carpeta llamada '{entry.name}' en la biblioteca.")  # error claro


def create_api(name: str, source: str = "") -> dict:  # crea un personaje nuevo (vacío) o un duplicado de otro
    _check_new_name(name)  # se valida el nombre
    if source:  # si se pidió duplicar...
        _path, _raw, original = api._read(source)  # ...se lee el original (valida su nombre y su JSON)
        data = copy.deepcopy(original)  # copia de los datos
        data["name"] = name  # el duplicado lleva el nombre nuevo (conserva el orden de las claves)
    else:  # si es un personaje vacío...
        data = {  # plantilla con todos los campos conocidos
            "config_version": store.SUPPORTED_VERSION,  # versión del formato
            "name": name,  # nombre
            "trigger": "",  # trigger word
            "face": "",  # rostro
            "hair_style": "",  # peinado
            "hair_color": "",  # color de pelo
            "body_type": "",  # cuerpo
            "expression": "",  # expresión base
            "negative": "",  # negativo
            "default_outfit": "",  # sin outfit por defecto todavía
            "outfits": {},  # sin outfits
            "accessories": {},  # sin accesorios
        }  # fin de la plantilla
    root = store.library_root()  # carpeta de la biblioteca
    folder = root / name  # carpeta del personaje nuevo
    try:  # se crea en disco
        root.mkdir(parents=True, exist_ok=True)  # la biblioteca misma, si no existía
        folder.mkdir()  # la carpeta del personaje (falla si alguien la creó justo ahora)
        store.write_json_atomic(folder / store.CHARACTER_FILE, data)  # su character.json
        (folder / store.REFS_DIR).mkdir()  # y su carpeta de referencias
    except FileExistsError as err:  # si la carpeta ya existía...
        raise api.EditorError(409, f"Ya existe una carpeta llamada '{name}'.") from err  # ...conflicto
    except OSError as err:  # cualquier otro problema de disco
        shutil.rmtree(folder, ignore_errors=True)  # se limpia lo que haya quedado a medias
        raise api.EditorError(500, f"No pude crear el personaje: {err}") from err  # error claro
    return {"name": name}  # el personaje se creó


def trash_folder(folder, name: str):  # mueve una carpeta de personaje a la papelera con fecha y hora; devuelve la ruta de destino
    trash = store.library_root() / constants.TRASH_DIR  # la papelera
    target = unique_stamped_path(trash, name)  # destino libre dentro de la papelera: nombre__fecha-hora (con contador si hay dos en el mismo segundo)
    try:  # se mueve
        trash.mkdir(parents=True, exist_ok=True)  # se crea la papelera si no existe
        shutil.move(str(folder), str(target))  # se mueve la carpeta completa (datos y referencias)
    except OSError as err:  # si falló (por ejemplo un archivo abierto en otro programa)...
        raise api.EditorError(500, f"No pude mover la carpeta a la papelera (¿hay un archivo abierto?): {err}") from err  # ...error claro
    return target  # dónde quedó


def trash_api(name: str) -> dict:  # manda un personaje completo a la papelera (no borra nada)
    with api._lock_for(name):  # nadie más guarda a este personaje mientras se mueve
        api._read(name)  # valida el nombre y que exista (con JSON legible)
        target = trash_folder(store.character_dir(name), name)  # se mueve a la papelera
    return {"trashed": target.name}  # nombre de la carpeta dentro de la papelera


def add_all_api(kind: str, name: str, entry, source: str = "") -> dict:  # copia un outfit o accesorio a los demás personajes que no lo tengan
    if kind not in ("outfit", "accessory"):  # solo existen estos dos tipos
        raise api.EditorError(400, "El tipo debe ser 'outfit' o 'accessory'.")  # error claro
    api._check_label(name, kind)  # se valida el nombre
    cleaned = (api._clean_outfits({name: entry}) if kind == "outfit" else api._clean_accessories({name: entry}))[name]  # se valida y limpia el contenido
    key = "outfits" if kind == "outfit" else "accessories"  # en qué campo del JSON va
    added, skipped, failed = [], [], []  # resultados por personaje
    for other in store.list_characters():  # para cada personaje de la biblioteca...
        if other == source:  # ...menos el que se está editando
            continue  # (ese ya lo tiene en pantalla)
        try:  # un fallo en uno no debe detener a los demás
            with api._lock_for(other):  # un guardado a la vez por personaje
                path, raw, data = api._read(other)  # se lee su estado actual
                bag = data.get(key) if isinstance(data.get(key), dict) else {}  # sus outfits o accesorios actuales
                if any(existing.casefold() == name.casefold() for existing in bag):  # si ya tiene uno con ese nombre...
                    skipped.append(other)  # ...no se toca (nunca se sobrescribe)
                    continue  # siguiente personaje
                bag = dict(bag)  # copia
                bag[name] = copy.deepcopy(cleaned)  # se agrega el nuevo
                data[key] = bag  # se pone en los datos
                path.with_name(path.name + ".bak").write_bytes(raw)  # respaldo de la versión anterior
                store.write_json_atomic(path, data)  # se guarda de forma atómica
                added.append(other)  # se anota como agregado
        except api.EditorError as err:  # si algo falló con ese personaje...
            failed.append({"name": other, "error": err.message})  # ...se anota el motivo
        except OSError as err:  # o un problema de disco...
            failed.append({"name": other, "error": str(err)})  # ...también se anota
    return {"added": added, "skipped": skipped, "failed": failed}  # resumen para mostrar en el editor
