# Gestión de imágenes de referencia desde el editor: listar, miniaturas, subir, renombrar y eliminar.
import io  # para trabajar con imágenes en memoria
import os  # para reemplazar archivos de forma atómica
import tempfile  # para crear el archivo temporal al subir
from pathlib import Path  # rutas de archivos y carpetas

try:  # cuando ComfyUI carga el paquete, los imports relativos funcionan
    from . import editor_api as api  # errores y validaciones del editor
    from . import library_store as store  # almacenamiento de la biblioteca
    from . import constants  # límites y nombres compartidos
    from ..core.atomic_io import unique_stamped_path  # nombre libre con fecha y hora
except ImportError:  # cuando se corre como script suelto (pruebas)
    import editor_api as api  # errores y validaciones del editor
    import library_store as store  # almacenamiento de la biblioteca
    import constants  # límites y nombres compartidos
    import sys  # para poder encontrar la carpeta core/ cuando se corre como script suelto
    from pathlib import Path as _Path  # ruta de este archivo
    _root = str(_Path(__file__).resolve().parents[1])  # raíz del paquete GmorksNodes (la que contiene core/)
    if _root not in sys.path:  # si todavía no está en el path...
        sys.path.insert(0, _root)  # ...se agrega
    from core.atomic_io import unique_stamped_path  # nombre libre con fecha y hora
FORMAT_EXT = {"PNG": ".png", "JPEG": ".jpg", "WEBP": ".webp"}  # extensión que le toca a cada formato de imagen


def _require_character(name: str) -> Path:  # valida el personaje y devuelve su carpeta
    try:  # el nombre se valida antes de tocar el disco
        folder = store.character_dir(name)  # carpeta del personaje (lanza error si el nombre no es seguro)
    except store.CharacterLibraryError as err:  # si no es válido...
        raise api.EditorError(400, str(err)) from err  # ...400
    if not (folder / store.CHARACTER_FILE).is_file():  # si el personaje no existe...
        raise api.EditorError(404, f"No existe el personaje '{name}'.")  # ...404
    return folder  # todo bien


def _lookup(name: str, ref: str) -> Path:  # busca una referencia por su nombre (sin extensión), sin distinguir mayúsculas
    _require_character(name)  # primero el personaje
    refs = store.list_refs(name)  # referencias que existen de verdad en disco
    if ref in refs:  # coincidencia exacta
        return refs[ref]  # ruta del archivo
    for stem, path in refs.items():  # si no, se busca sin distinguir mayúsculas (así "face" encuentra "Face.PNG")
        if stem.casefold() == ref.casefold():  # si coincide...
            return path  # ...esa es la imagen
    raise api.EditorError(404, f"{name} no tiene la referencia '{ref}'.")  # si no hay ninguna, 404 (así nunca se usa un texto del usuario como ruta)


def _files_with_stem(refs_dir: Path, stem: str) -> list:  # todos los archivos de imagen con ese nombre (sin distinguir mayúsculas ni extensión)
    if not refs_dir.is_dir():  # si no existe la carpeta...
        return []  # ...no hay archivos
    return [f for f in refs_dir.iterdir() if f.is_file() and f.suffix.lower() in store.REF_EXTS and f.stem.casefold() == stem.casefold()]  # los que coinciden


def _archive(path: Path) -> None:  # mueve un archivo a refs/_old en lugar de borrarlo
    old = path.parent / constants.OLD_DIR  # carpeta de archivo
    old.mkdir(exist_ok=True)  # se crea si no existe
    target = unique_stamped_path(old, path.stem, path.suffix)  # nombre archivado libre: nombre__fecha-hora.ext (con contador si hay dos en el mismo segundo)
    os.replace(path, target)  # se mueve


def list_refs_api(name: str) -> dict:  # lista las referencias de un personaje con sus datos
    _require_character(name)  # valida el personaje
    items = []  # aquí se juntan los datos
    for stem, path in store.list_refs(name).items():  # para cada referencia...
        stat = path.stat()  # tamaño y fecha
        width = height = None  # dimensiones (si se pueden leer)
        try:  # PIL viene con ComfyUI
            from PIL import Image  # librería de imágenes
            with Image.open(path) as img:  # se abre la imagen
                width, height = img.size  # ancho y alto
        except Exception:  # si no se pudo leer...
            pass  # ...se deja sin dimensiones
        items.append({"name": stem, "filename": path.name, "size": stat.st_size, "mtime": stat.st_mtime_ns, "width": width, "height": height})  # datos de la referencia
    return {"refs": items}  # la lista


def thumb_api(name: str, ref: str) -> bytes:  # genera una miniatura PNG de una referencia
    path = _lookup(name, ref)  # ruta de la imagen
    try:  # se intenta leer y reducir
        from PIL import Image, ImageOps  # librería de imágenes
        with Image.open(path) as img:  # se abre
            img = ImageOps.exif_transpose(img)  # se respeta la rotación de los metadatos
            img.thumbnail((constants.THUMB_SIZE, constants.THUMB_SIZE))  # se reduce manteniendo la proporción
            if img.mode not in ("RGB", "RGBA"):  # modos raros (paleta, 16 bits, CMYK...)
                img = img.convert("RGBA" if "A" in img.getbands() else "RGB")  # se pasan a RGB o RGBA
            buffer = io.BytesIO()  # memoria donde se escribe el PNG
            img.save(buffer, "PNG")  # se guarda como PNG
            return buffer.getvalue()  # los bytes de la miniatura
    except Exception as err:  # si algo falla...
        raise api.EditorError(422, f"No pude leer la imagen '{ref}': {err}") from err  # ...error claro


def upload_api(name: str, ref: str, data: bytes, overwrite: bool = False) -> dict:  # guarda una imagen subida como referencia
    folder = _require_character(name)  # valida el personaje
    if not store.is_safe_name(ref):  # el nombre de la referencia debe ser seguro
        raise api.EditorError(400, f"Nombre de referencia no válido: {ref!r}. Usa letras, números, espacios, _ y -; sin empezar con _.")  # error claro
    if not data:  # si no llegó nada...
        raise api.EditorError(400, "No llegó ninguna imagen.")  # ...error claro
    if len(data) > constants.MAX_IMAGE_UPLOAD:  # si es demasiado grande...
        raise api.EditorError(413, f"La imagen pesa más de {constants.MAX_IMAGE_UPLOAD // 1_000_000} MB.")  # ...error claro
    try:  # se comprueba que de verdad sea una imagen
        from PIL import Image  # librería de imágenes
        with Image.open(io.BytesIO(data)) as img:  # se abre desde memoria
            fmt = img.format  # formato real (PNG, JPEG, WEBP...)
            img.verify()  # revisa que el archivo no esté corrupto
    except Exception as err:  # si no se pudo abrir...
        raise api.EditorError(422, "El archivo no es una imagen válida (png, jpg o webp).") from err  # ...error claro
    ext = FORMAT_EXT.get(fmt)  # extensión que le toca según su formato real
    if not ext:  # si es un formato que no usamos...
        raise api.EditorError(422, f"El formato {fmt} no está soportado; usa png, jpg o webp.")  # ...error claro
    refs_dir = folder / store.REFS_DIR  # carpeta refs/ del personaje
    refs_dir.mkdir(exist_ok=True)  # se crea si no existe
    clashes = _files_with_stem(refs_dir, ref)  # archivos que ya usan ese nombre
    if clashes and not overwrite:  # si ya existe y no se pidió reemplazar...
        raise api.EditorError(409, f"Ya existe la referencia '{clashes[0].stem}'.", {"exists": clashes[0].stem})  # ...se avisa
    for old in clashes:  # si se pidió reemplazar...
        _archive(old)  # ...lo anterior se archiva en refs/_old (no se pierde)
    target = refs_dir / f"{ref}{ext}"  # archivo final
    fd, tmp_name = tempfile.mkstemp(dir=refs_dir, prefix=".up_", suffix=".tmp")  # archivo temporal en la misma carpeta
    try:  # se escribe
        with os.fdopen(fd, "wb") as handle:  # abre el temporal
            handle.write(data)  # escribe la imagen
        os.replace(tmp_name, target)  # y lo pone en su lugar de un solo golpe
    except OSError as err:  # si falló la escritura...
        if os.path.exists(tmp_name):  # ...y quedó el temporal...
            os.remove(tmp_name)  # ...se borra
        raise api.EditorError(500, f"No pude guardar la imagen: {err}") from err  # error claro
    return {"name": ref, "filename": target.name}  # lo que quedó guardado


def rename_api(name: str, ref: str, new_ref: str) -> dict:  # cambia el nombre de una referencia
    path = _lookup(name, ref)  # la referencia actual
    if not store.is_safe_name(new_ref):  # el nombre nuevo debe ser seguro
        raise api.EditorError(400, f"Nombre de referencia no válido: {new_ref!r}.")  # error claro
    refs_dir = path.parent  # su carpeta
    others = [f for f in _files_with_stem(refs_dir, new_ref) if f != path]  # otros archivos que ya usan el nombre nuevo
    if others:  # si choca con otro...
        raise api.EditorError(409, f"Ya existe la referencia '{others[0].stem}'.")  # ...error claro
    target = refs_dir / f"{new_ref}{path.suffix.lower()}"  # nombre nuevo con la misma extensión
    try:  # se renombra
        os.replace(path, target)  # cambia el nombre
    except OSError as err:  # si falló (archivo abierto en otro programa...)
        raise api.EditorError(500, f"No pude renombrar la imagen: {err}") from err  # error claro
    return {"name": new_ref, "filename": target.name}  # lo que quedó


def delete_api(name: str, ref: str) -> dict:  # "elimina" una referencia: la archiva en refs/_old
    path = _lookup(name, ref)  # la referencia
    try:  # se archivan todos los archivos con ese nombre (si hubiera varias extensiones)
        for file in _files_with_stem(path.parent, ref):  # cada archivo con ese nombre
            _archive(file)  # se mueve a refs/_old
    except OSError as err:  # si falló...
        raise api.EditorError(500, f"No pude archivar la imagen: {err}") from err  # ...error claro
    return {"archived": ref}  # listo
