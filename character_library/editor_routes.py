# Rutas web del editor (pegamento entre ComfyUI y la lógica del editor).
import asyncio  # para hacer el trabajo pesado (zip) sin bloquear el servidor
import json  # para interpretar el cuerpo de las peticiones
import os  # para borrar el zip temporal y medir su tamaño
from urllib.parse import urlparse  # para comparar el origen de la petición

from aiohttp import web  # servidor web que usa ComfyUI

try:  # cuando ComfyUI carga el paquete, los imports relativos funcionan
    from . import editor_api as api  # lectura y guardado de personajes
    from . import editor_backup as backup  # respaldo y restauración
    from . import editor_characters as characters  # crear, duplicar, papelera y copiar a todos
    from . import editor_refs as refs  # imágenes de referencia
    from . import constants  # límites compartidos
except ImportError:  # cuando se corre como script suelto (pruebas)
    import editor_api as api  # lectura y guardado de personajes
    import editor_backup as backup  # respaldo y restauración
    import editor_characters as characters  # crear, duplicar, papelera y copiar a todos
    import editor_refs as refs  # imágenes de referencia
    import constants  # límites compartidos

PREFIX = "/gmorks/character_library"  # todas las rutas empiezan con esto



def _error_response(err) -> web.Response:  # convierte un EditorError en una respuesta JSON
    body = {"error": err.message}  # el mensaje para el usuario
    body.update(err.extra)  # y los datos extra (por ejemplo la revisión actual)
    return web.json_response(body, status=err.status)  # respuesta con el código HTTP del error


def _check_write_allowed(request) -> None:  # protecciones extra para las rutas que escriben
    if request.headers.get("X-Character-Library") != "1":  # exige una cabecera propia (un sitio externo no puede mandarla sin permiso)
        raise api.EditorError(403, "Falta la cabecera X-Character-Library.")  # si falta, se rechaza
    origin = request.headers.get("Origin")  # de dónde viene la petición (si el navegador lo informa)
    if origin and urlparse(origin).netloc != request.headers.get("Host"):  # si viene de otro sitio...
        raise api.EditorError(403, "Origen no permitido.")  # ...se rechaza


async def _read_json(request) -> dict:  # lee el cuerpo de una petición como un objeto JSON
    raw = await request.read()  # cuerpo de la petición
    if len(raw) > constants.MAX_JSON_BODY:  # si es demasiado grande...
        raise api.EditorError(413, "Petición demasiado grande.")  # ...se rechaza
    try:  # se interpreta como JSON
        body = json.loads(raw.decode("utf-8"))  # el cuerpo debe ser JSON
    except (UnicodeDecodeError, json.JSONDecodeError) as err:  # si no lo es...
        raise api.EditorError(400, "El cuerpo de la petición no es JSON válido.") from err  # ...error claro
    if not isinstance(body, dict):  # debe ser un objeto { ... }
        raise api.EditorError(400, "El cuerpo de la petición debe ser un objeto JSON.")  # error claro
    return body  # el objeto


def _json_post(action):  # fábrica de rutas POST con JSON: protecciones + errores claros
    async def handler(request) -> web.Response:  # la ruta
        try:  # se intenta
            _check_write_allowed(request)  # primero las protecciones
            return web.json_response(action(await _read_json(request)))  # se ejecuta la acción y se responde con su resultado
        except api.EditorError as err:  # si algo falla...
            return _error_response(err)  # ...se responde con el error claro
    return handler  # se devuelve la ruta lista


async def list_characters(request) -> web.Response:  # GET /gmorks/character_library/characters
    return web.json_response(api.list_api())  # lista de personajes y nombres reservados


async def get_character(request) -> web.Response:  # GET /gmorks/character_library/character?name=...
    try:  # se intenta leer
        return web.json_response(api.get_api(request.query.get("name", "")))  # datos y revisión del personaje
    except api.EditorError as err:  # si algo falla...
        return _error_response(err)  # ...se responde con el error claro


async def list_refs(request) -> web.Response:  # GET /gmorks/character_library/refs?name=...
    try:  # se intenta
        return web.json_response(refs.list_refs_api(request.query.get("name", "")))  # referencias del personaje
    except api.EditorError as err:  # si algo falla...
        return _error_response(err)  # ...error claro


async def ref_thumb(request) -> web.Response:  # GET /gmorks/character_library/ref_thumb?name=...&ref=...
    try:  # se intenta
        png = refs.thumb_api(request.query.get("name", ""), request.query.get("ref", ""))  # miniatura
        return web.Response(body=png, content_type="image/png", headers={"Cache-Control": "no-cache"})  # se envía como imagen
    except api.EditorError as err:  # si algo falla...
        return _error_response(err)  # ...error claro


async def upload_ref(request) -> web.Response:  # POST /gmorks/character_library/ref?name=...&ref=...&overwrite=1 (el cuerpo es la imagen)
    try:  # se intenta
        _check_write_allowed(request)  # primero las protecciones
        if request.content_length is not None and request.content_length > constants.MAX_IMAGE_UPLOAD:  # si declara ser demasiado grande...
            raise api.EditorError(413, f"La imagen pesa más de {constants.MAX_IMAGE_UPLOAD // 1_000_000} MB.")  # ...se rechaza sin leerla
        data = await request.read()  # los bytes de la imagen
        result = refs.upload_api(request.query.get("name", ""), request.query.get("ref", ""), data, request.query.get("overwrite") == "1")  # se guarda
        return web.json_response(result)  # lo que quedó guardado
    except api.EditorError as err:  # si algo falla...
        return _error_response(err)  # ...error claro


async def download_backup(request) -> web.StreamResponse:  # GET /gmorks/character_library/backup (descarga el zip de respaldo)
    loop = asyncio.get_running_loop()  # el bucle de eventos del servidor
    try:  # se arma el zip fuera del hilo principal para no congelar ComfyUI
        path, filename = await loop.run_in_executor(None, backup.create_backup_zip)  # ruta del zip temporal y nombre sugerido
    except api.EditorError as err:  # si algo falla con un error claro...
        return _error_response(err)  # ...se responde con él
    except Exception as err:  # cualquier otro problema (disco, permisos...)
        return _error_response(api.EditorError(500, f"No pude crear el respaldo: {err}"))  # error claro
    try:  # se envía el zip y al final se borra el temporal
        response = web.StreamResponse(headers={  # cabeceras de la descarga
            "Content-Type": "application/zip",  # es un zip
            "Content-Disposition": f'attachment; filename="{filename}"',  # el navegador lo descarga con este nombre
            "Content-Length": str(os.path.getsize(path)),  # tamaño del archivo
            "Cache-Control": "no-store",  # no se guarda en caché
        })  # fin de las cabeceras
        await response.prepare(request)  # empieza la respuesta
        with open(path, "rb") as handle:  # se abre el zip temporal
            while True:  # se envía por trozos
                chunk = handle.read(1 << 20)  # 1 MB
                if not chunk:  # si ya no hay más...
                    break  # ...se termina
                await response.write(chunk)  # se envía el trozo
        await response.write_eof()  # fin de la respuesta
        return response  # listo
    finally:  # pase lo que pase...
        try:  # ...se borra el zip temporal
            os.remove(path)  # borrado
        except OSError:  # si no se pudo...
            pass  # ...no pasa nada


async def restore_backup(request) -> web.Response:  # POST /gmorks/character_library/backup/restore?mode=preview|add|replace (el cuerpo es el zip)
    try:  # se intenta
        _check_write_allowed(request)  # primero las protecciones
        if request.content_length is not None and request.content_length > constants.MAX_RESTORE_BODY:  # si declara ser demasiado grande...
            raise api.EditorError(413, f"El zip pesa más de {constants.MAX_RESTORE_BODY // 1_000_000} MB.")  # ...se rechaza sin leerlo
        raw = await request.read()  # los bytes del zip
        if len(raw) > constants.MAX_RESTORE_BODY:  # si en realidad era demasiado grande...
            raise api.EditorError(413, f"El zip pesa más de {constants.MAX_RESTORE_BODY // 1_000_000} MB.")  # ...se rechaza
        mode = request.query.get("mode", "")  # qué hacer: preview, add o replace
        loop = asyncio.get_running_loop()  # el bucle de eventos del servidor
        if mode == "preview":  # vista previa: no escribe nada
            result = await loop.run_in_executor(None, backup.preview_api, raw)  # se valida y se describe
        else:  # restaurar de verdad
            result = await loop.run_in_executor(None, backup.restore_api, raw, mode)  # se valida y se restaura
        return web.json_response(result)  # el resultado
    except api.EditorError as err:  # si algo falla...
        return _error_response(err)  # ...error claro


def register(routes) -> None:  # registra las rutas en el servidor de ComfyUI
    routes.get(PREFIX + "/characters")(list_characters)  # lista de personajes
    routes.get(PREFIX + "/character")(get_character)  # leer un personaje
    routes.post(PREFIX + "/character")(_json_post(lambda b: api.save_api(b.get("name", ""), b.get("data"), b.get("revision"))))  # guardar un personaje
    routes.post(PREFIX + "/character/create")(_json_post(lambda b: characters.create_api(b.get("name", ""), b.get("source", "") or "")))  # crear o duplicar
    routes.post(PREFIX + "/character/trash")(_json_post(lambda b: characters.trash_api(b.get("name", ""))))  # enviar a la papelera
    routes.post(PREFIX + "/entries/add_all")(_json_post(lambda b: characters.add_all_api(b.get("kind", ""), b.get("name", ""), b.get("entry"), b.get("source", "") or "")))  # copiar a todos
    routes.get(PREFIX + "/refs")(list_refs)  # listar referencias
    routes.get(PREFIX + "/ref_thumb")(ref_thumb)  # miniatura de una referencia
    routes.post(PREFIX + "/ref")(upload_ref)  # subir una referencia
    routes.post(PREFIX + "/ref/rename")(_json_post(lambda b: refs.rename_api(b.get("name", ""), b.get("ref", ""), b.get("new_ref", ""))))  # renombrar
    routes.post(PREFIX + "/ref/delete")(_json_post(lambda b: refs.delete_api(b.get("name", ""), b.get("ref", ""))))  # eliminar (archivar)
    routes.get(PREFIX + "/backup")(download_backup)  # descargar el respaldo
    routes.post(PREFIX + "/backup/restore")(restore_backup)  # restaurar un respaldo
