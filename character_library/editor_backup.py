# Respaldo y restauración de la biblioteca: arma el zip y restaura uno subido con validación estricta.
import io  # para trabajar con archivos en memoria
import json  # para leer y escribir el manifiesto y los character.json
import os  # para rutas, borrado de temporales y reemplazo atómico
import shutil  # para borrar la carpeta temporal de la restauración
import tempfile  # para crear archivos y carpetas temporales
import time  # para la fecha y hora del nombre del respaldo
import zipfile  # para leer y escribir archivos zip
from datetime import datetime  # para la fecha del manifiesto
from pathlib import Path  # rutas de archivos y carpetas

try:  # cuando ComfyUI carga el paquete, los imports relativos funcionan
    from . import editor_api as api  # errores y candados del editor
    from . import editor_characters as characters  # mover carpetas a la papelera
    from . import library_store as store  # almacenamiento de la biblioteca
    from . import constants  # límites compartidos
except ImportError:  # cuando se corre como script suelto (pruebas)
    import editor_api as api  # errores y candados del editor
    import editor_characters as characters  # mover carpetas a la papelera
    import library_store as store  # almacenamiento de la biblioteca
    import constants  # límites compartidos

FORMAT = "character_library_backup"  # nombre del formato (va en el manifiesto)
FORMAT_VERSION = 1  # versión del formato de respaldo que este código entiende
MANIFEST = "manifest.json"  # nombre del manifiesto dentro del zip



def create_backup_zip():  # arma el zip de respaldo en un archivo temporal; devuelve (ruta, nombre sugerido)
    names = store.list_characters()  # personajes de la biblioteca
    manifest = {  # datos del respaldo
        "format": FORMAT,  # nombre del formato
        "version": FORMAT_VERSION,  # versión del formato
        "created": datetime.now().isoformat(timespec="seconds"),  # fecha y hora
        "characters": [],  # lista de personajes (se llena abajo)
    }  # fin del manifiesto
    fd, tmp = tempfile.mkstemp(prefix="character_library_", suffix=".zip")  # archivo temporal fuera de la biblioteca
    os.close(fd)  # se cierra el descriptor; ZipFile lo abre por su cuenta
    try:  # si algo falla, se borra el temporal
        with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as archive:  # se abre el zip para escribir
            for name in names:  # para cada personaje...
                folder = store.character_dir(name)  # ...su carpeta
                archive.write(folder / store.CHARACTER_FILE, f"{name}/{store.CHARACTER_FILE}")  # ...su character.json
                saved = []  # imágenes que entran al respaldo
                refs_dir = folder / store.REFS_DIR  # su carpeta de referencias
                if refs_dir.is_dir():  # si existe...
                    for file in sorted(refs_dir.iterdir(), key=lambda p: p.name.casefold()):  # ...se recorre en orden
                        if file.is_file() and file.suffix.lower() in store.REF_EXTS:  # solo imágenes (se excluyen _old, .tmp y .bak)
                            archive.write(file, f"{name}/{store.REFS_DIR}/{file.name}")  # se agrega la imagen
                            saved.append(file.name)  # se anota en el manifiesto
                manifest["characters"].append({"name": name, "refs": saved})  # personaje y sus imágenes
            archive.writestr(MANIFEST, json.dumps(manifest, ensure_ascii=False, indent=2))  # el manifiesto va al final
    except BaseException:  # si hubo cualquier error...
        os.remove(tmp)  # ...no se deja un zip a medias
        raise  # y se vuelve a lanzar el error
    return tmp, f"character_library_{time.strftime('%Y%m%d-%H%M%S')}.zip"  # ruta del zip y nombre sugerido para la descarga


def _bad(message: str):  # crea el error 422 que se muestra cuando el zip no es válido
    return api.EditorError(422, message)  # error claro


def _classify(info):  # revisa un elemento del zip y dice qué es: ("manifest"|"json"|"ref", personaje, archivo)
    path = info.filename  # ruta dentro del zip
    if "\\" in path or "\x00" in path or path.startswith("/"):  # barras invertidas, nulos o ruta absoluta
        raise _bad(f"Ruta no permitida en el zip: {path!r}")  # se rechaza
    parts = path.split("/")  # partes de la ruta
    if any(part in ("", ".", "..") for part in parts) or ":" in parts[0]:  # segmentos vacíos o de escape, o letra de unidad
        raise _bad(f"Ruta no permitida en el zip: {path!r}")  # se rechaza
    if info.flag_bits & 0x1:  # archivo cifrado
        raise _bad(f"El zip trae archivos cifrados ({path!r}); no se pueden restaurar.")  # se rechaza
    if (info.external_attr >> 16) & 0o170000 == 0o120000:  # enlace simbólico
        raise _bad(f"El zip trae un enlace simbólico ({path!r}); no se permite.")  # se rechaza
    if parts == [MANIFEST]:  # el manifiesto
        return "manifest", None, None  # es el manifiesto
    if len(parts) == 2 and parts[1] == store.CHARACTER_FILE and store.is_safe_name(parts[0]):  # Personaje/character.json
        return "json", parts[0], None  # es el JSON de un personaje
    if len(parts) == 3 and parts[1] == store.REFS_DIR and store.is_safe_name(parts[0]):  # Personaje/refs/archivo
        file = parts[2]  # nombre del archivo
        stem, ext = os.path.splitext(file)  # nombre y extensión
        valid = bool(stem) and not file.startswith(".") and len(file) <= constants.MAX_IMAGE_NAME_LEN and ext.lower() in store.REF_EXTS and not (set(file) & constants.BAD_FILENAME_CHARS) and not any(ord(ch) < 32 for ch in file)  # nombre aceptable
        if valid:  # si el nombre es aceptable...
            return "ref", parts[0], file  # ...es una imagen de referencia
    raise _bad(f"Estructura no reconocida en el zip: {path!r}. Se espera Personaje/character.json y Personaje/refs/imagen.png.")  # cualquier otra cosa se rechaza


def _read_limited(archive, info, limit: int) -> bytes:  # lee un archivo del zip sin pasarse del límite (aunque el encabezado mienta)
    with archive.open(info) as handle:  # se abre el archivo
        data = handle.read(limit + 1)  # se lee un byte de más para detectar excesos
    if len(data) > limit:  # si se pasó...
        raise _bad(f"{info.filename!r} pesa más de lo permitido ({limit // 1_000_000} MB).")  # ...se rechaza
    return data  # los bytes


def inspect_zip(raw: bytes):  # valida un zip completo y devuelve (manifiesto, {personaje: {"json": bytes, "refs": {archivo: bytes}}})
    if not raw:  # si no llegó nada...
        raise _bad("No llegó ningún archivo.")  # ...error claro
    try:  # se abre como zip
        archive = zipfile.ZipFile(io.BytesIO(raw))  # el zip en memoria
    except zipfile.BadZipFile as err:  # si no es un zip...
        raise _bad("El archivo no es un zip válido.") from err  # ...error claro
    with archive:  # se cierra al terminar
        infos = [info for info in archive.infolist() if not info.is_dir()]  # solo archivos (las carpetas vacías se ignoran)
        if not infos:  # si está vacío...
            raise _bad("El zip está vacío.")  # ...error claro
        if len(infos) > constants.MAX_ZIP_ENTRIES:  # demasiados archivos
            raise _bad(f"El zip trae demasiados archivos (máximo {constants.MAX_ZIP_ENTRIES}).")  # error claro
        if sum(info.file_size for info in infos) > constants.MAX_UNCOMPRESSED_TOTAL:  # demasiado grande una vez descomprimido
            raise _bad(f"El contenido descomprimido supera {constants.MAX_UNCOMPRESSED_TOTAL // 1_000_000} MB.")  # error claro
        try:  # se comprueban los CRC (detecta zips corruptos)
            broken = archive.testzip()  # primer archivo dañado (o None)
        except (RuntimeError, zipfile.BadZipFile, NotImplementedError) as err:  # cifrado, método raro...
            raise _bad(f"No pude leer el zip: {err}") from err  # error claro
        if broken:  # si hay un archivo dañado...
            raise _bad(f"El zip está dañado ({broken!r}).")  # ...error claro
        manifest = None  # manifiesto (si el zip lo trae)
        found = {}  # personajes encontrados
        seen_names = {}  # nombres de personaje en minúsculas, para detectar choques
        seen_files = set()  # rutas ya vistas en minúsculas, para detectar repetidos
        for info in infos:  # se revisa cada archivo
            kind, name, filename = _classify(info)  # qué es (lanza error si no es válido)
            key = info.filename.casefold()  # ruta sin distinguir mayúsculas
            if key in seen_files:  # si ya se vio...
                raise _bad(f"El zip trae un archivo repetido: {info.filename!r}.")  # ...se rechaza
            seen_files.add(key)  # se anota
            if kind == "manifest":  # el manifiesto
                try:  # se interpreta
                    manifest = json.loads(_read_limited(archive, info, constants.MAX_JSON_SIZE).decode("utf-8-sig"))  # JSON del manifiesto
                except (UnicodeDecodeError, json.JSONDecodeError) as err:  # si no es JSON...
                    raise _bad("El manifiesto del zip no es un JSON válido.") from err  # ...se rechaza
                if not isinstance(manifest, dict) or manifest.get("format") != FORMAT:  # debe ser de este formato
                    raise _bad("El manifiesto no corresponde a un respaldo de Character Library.")  # se rechaza
                version = manifest.get("version")  # versión del respaldo
                if not isinstance(version, int) or version > FORMAT_VERSION:  # si es más nueva que lo que entiendo...
                    raise _bad(f"El respaldo es de una versión más nueva ({version!r}); actualiza el nodo para restaurarlo.")  # ...se rechaza
                continue  # siguiente archivo
            if seen_names.setdefault(name.casefold(), name) != name:  # dos personajes que solo difieren en mayúsculas...
                raise _bad(f"El zip trae dos personajes que solo difieren en mayúsculas: {name!r} y {seen_names[name.casefold()]!r}.")  # ...se rechaza
            entry = found.setdefault(name, {"json": None, "refs": {}})  # datos del personaje
            if kind == "json":  # su character.json
                data = _read_limited(archive, info, constants.MAX_JSON_SIZE)  # bytes del JSON
                try:  # se comprueba que sea un objeto JSON
                    parsed = json.loads(data.decode("utf-8-sig"))  # se interpreta
                except (UnicodeDecodeError, json.JSONDecodeError) as err:  # si está roto...
                    raise _bad(f"El character.json de {name!r} no es un JSON válido: {err}") from err  # ...se rechaza
                if not isinstance(parsed, dict):  # debe ser un objeto { ... }
                    raise _bad(f"El character.json de {name!r} debe ser un objeto JSON entre llaves.")  # se rechaza
                entry["json"] = data  # se guardan los bytes tal cual (no se reescribe nada)
            else:  # una imagen de referencia
                data = _read_limited(archive, info, constants.MAX_IMAGE_UPLOAD)  # bytes de la imagen
                try:  # se comprueba que de verdad sea una imagen
                    from PIL import Image  # librería de imágenes (viene con ComfyUI)
                    with Image.open(io.BytesIO(data)) as img:  # se abre desde memoria
                        img.verify()  # revisa que no esté corrupta
                except Exception as err:  # si no es una imagen...
                    raise _bad(f"{info.filename!r} no es una imagen válida.") from err  # ...se rechaza
                entry["refs"][filename] = data  # se guarda la imagen
        if not found:  # si no hay ningún personaje...
            raise _bad("El zip no trae ningún personaje.")  # ...error claro
        for name, entry in found.items():  # cada personaje debe traer su JSON
            if entry["json"] is None:  # si falta...
                raise _bad(f"Al personaje {name!r} le falta su character.json en el zip.")  # ...se rechaza
    return manifest, found  # todo validado


def _existing_folders() -> dict:  # carpetas que ya existen en la biblioteca: {nombre en minúsculas: nombre real}
    root = store.library_root()  # carpeta de la biblioteca
    if not root.is_dir():  # si no existe todavía...
        return {}  # ...no hay nada
    return {entry.name.casefold(): entry.name for entry in root.iterdir() if entry.is_dir() and store.is_safe_name(entry.name)}  # solo carpetas de personaje


def preview_api(raw: bytes) -> dict:  # vista previa: valida el zip y dice qué haría, sin escribir nada
    manifest, found = inspect_zip(raw)  # se valida todo
    existing = _existing_folders()  # lo que ya hay
    listing = [{"name": name, "exists": name.casefold() in existing, "refs": len(entry["refs"])} for name, entry in sorted(found.items(), key=lambda kv: kv[0].casefold())]  # una fila por personaje
    info = {"created": manifest.get("created"), "version": manifest.get("version")} if manifest else None  # datos del manifiesto (si hay)
    return {"manifest": info, "characters": listing}  # lo que se le muestra al usuario


def restore_api(raw: bytes, mode: str) -> dict:  # restaura el zip: "add" (solo los que no existen) o "replace" (reemplaza los que existen)
    if mode not in ("add", "replace"):  # solo existen estos dos modos
        raise api.EditorError(400, "El modo debe ser 'add' o 'replace'.")  # error claro
    _manifest, found = inspect_zip(raw)  # se valida TODO antes de escribir cualquier cosa
    root = store.library_root()  # carpeta de la biblioteca
    existing = _existing_folders()  # lo que ya hay
    restored, skipped, trashed, failed = [], [], [], []  # resultados
    plan = []  # personajes que sí se van a escribir
    for name in sorted(found, key=str.casefold):  # para cada personaje del zip...
        if name.casefold() in existing and mode == "add":  # ...si ya existe y solo se agregan los nuevos...
            skipped.append(name)  # ...se salta
        else:  # si no...
            plan.append(name)  # ...se escribe
    if not plan:  # si no hay nada que escribir...
        return {"restored": [], "skipped": skipped, "trashed": [], "failed": []}  # ...se responde sin tocar el disco
    try:  # se prepara una carpeta temporal dentro de la biblioteca (para poder mover sin cruzar discos)
        root.mkdir(parents=True, exist_ok=True)  # la biblioteca misma, si no existía
        stage = Path(tempfile.mkdtemp(prefix=".restore_", dir=root))  # carpeta temporal (empieza con punto: el nodo la ignora)
    except OSError as err:  # si no se pudo...
        raise api.EditorError(500, f"No pude preparar la restauración: {err}") from err  # ...error claro
    try:  # se escribe todo primero en la carpeta temporal
        for name in plan:  # para cada personaje a restaurar...
            folder = stage / name  # ...su carpeta temporal
            (folder / store.REFS_DIR).mkdir(parents=True)  # ...con su refs/
            (folder / store.CHARACTER_FILE).write_bytes(found[name]["json"])  # ...su JSON tal cual venía
            for filename, data in found[name]["refs"].items():  # ...y sus imágenes
                (folder / store.REFS_DIR / filename).write_bytes(data)  # ...cada una
    except OSError as err:  # si falló la escritura temporal...
        shutil.rmtree(stage, ignore_errors=True)  # ...se limpia
        raise api.EditorError(500, f"No pude escribir los archivos de la restauración: {err}") from err  # ...y no se toca la biblioteca
    for name in plan:  # ya todo está listo: se mueve personaje por personaje a su lugar
        old_target = None  # a dónde se movió el anterior (para poder deshacer)
        try:  # se mueve este personaje
            with api._lock_for(name):  # nadie más guarda a este personaje mientras tanto
                current = _existing_folders().get(name.casefold())  # ¿existe ahora mismo?
                if current:  # si ya existe (modo replace)...
                    old_target = characters.trash_folder(root / current, current)  # ...el actual va a la papelera con fecha
                    trashed.append(old_target.name)  # ...se anota
                os.replace(stage / name, root / name)  # el restaurado ocupa su lugar
            restored.append(name)  # se anota como restaurado
        except (OSError, api.EditorError) as err:  # si algo falló con este personaje...
            if old_target is not None and old_target.exists() and not (root / name).exists():  # ...y el anterior ya estaba en la papelera...
                try:  # ...se intenta devolverlo a su lugar
                    shutil.move(str(old_target), str(root / name))  # se deshace
                    trashed.remove(old_target.name)  # ya no está en la papelera
                except OSError:  # si tampoco se pudo...
                    pass  # ...queda en la papelera (se informa abajo)
            failed.append({"name": name, "error": getattr(err, "message", str(err))})  # se anota el motivo
    shutil.rmtree(stage, ignore_errors=True)  # se limpia la carpeta temporal
    return {"restored": restored, "skipped": skipped, "trashed": trashed, "failed": failed}  # resumen para mostrar
