"""Puente web de Watch Point (Etapas W1, W2 y W3).

Conecta el nodo con el visor del navegador:
  - El nodo guarda las imágenes en el historial (history.py) y avisa aquí.
  - Este módulo anuncia los cambios por WebSocket a las pestañas abiertas y sirve
    las imágenes, miniaturas y textos del historial por HTTP.

Reglas de diseño (Spec §2.2 y §7):
  - El nodo solo PUBLICA y sigue: nunca espera respuesta de ningún navegador.
  - Cualquier fallo aquí se registra en el log y NUNCA llega al workflow.
  - W2: cada pestaña tiene su propia cola y su propio "escritor": los mensajes
    llegan en orden, una pestaña lenta no frena a las demás y, si una se atrasa
    demasiado, se desconecta sola (el visor se reconecta).
  - W3: el navegador nunca manda rutas de archivo; solo ids que se buscan en el
    índice del historial (no hay forma de pedir archivos fuera de él).
"""

import asyncio  # para colas y tareas sin bloquear el servidor
import base64  # para mandar el frame del preview dentro del mensaje JSON
import io  # para codificar el frame en memoria (sin tocar el disco)
import json  # para leer los mensajes que manda el navegador
import os  # para armar la ruta del archivo HTML del visor
import time  # para limitar los frames por segundo del preview
from urllib.parse import urlparse  # para comparar el origen de la petición

from aiohttp import WSMsgType, web  # servidor web que ya usa ComfyUI

from . import discord_send  # envío manual a Discord (W4)
from . import history  # historial de imágenes en disco (W3)
from .logger import wp_logger  # log estructurado de Watch Point

PREFIX = "/gmorks/watchpoint"  # todas las rutas del visor empiezan con esto
PROTOCOL_VERSION = 2  # versión del protocolo de mensajes (W3 cambió el formato: 1 -> 2; W4 solo agrega mensajes nuevos)
SEND_TIMEOUT = 2.0  # segundos máximos para enviarle UN mensaje a un navegador
QUEUE_MAX = 256  # mensajes pendientes por pestaña (holgado para ráfagas); si se llena, esa pestaña se desconecta
MAX_JSON_BODY = 64 * 1024  # tamaño máximo de una petición POST (64 KB)
MAX_DELETE_IDS = 500  # máximo de ids por petición de borrado
EXEC_POLL_SECONDS = 1.0  # cada cuánto se revisa si ComfyUI está ejecutando (solo mientras haya pestañas abiertas)
LIVE_FPS = 2.0  # frames por segundo máximos del preview que se mandan al visor (decisión: unos 2 fps)
LIVE_MAX_SIDE = 512  # lado máximo (px) del frame que se manda; nunca más grande que --preview-size de ComfyUI
LIVE_JPEG_QUALITY = 70  # calidad del JPEG del preview (1-95); más baja = más liviano
COMPONENT = "WebBridge"  # nombre que aparece en el log
_VIEWER_FILE = os.path.join(os.path.dirname(__file__), "viewer", "index.html")  # página del visor

_clients = {}  # pestaña (WebSocket) -> su cola de mensajes (solo se toca desde el hilo del servidor)
_exec_running = False  # último estado de ejecución que se anunció a las pestañas
_exec_task = None  # tarea que vigila la cola de ComfyUI (solo existe mientras hay pestañas abiertas)
_exec_prompt_id = None  # id del prompt que se está ejecutando (el último que se anunció)
_latest_frame = None  # último frame de preview (carril propio: el nuevo reemplaza al que no se alcanzó a mandar)
_frame_pending = set()  # pestañas que ya tienen un "aviso de frame" esperando en su cola (máximo uno por pestaña)
_FRAME_TICK = object()  # marca que se mete en la cola de una pestaña para decir "hay un frame nuevo"
_last_frame_at = 0.0  # cuándo se mandó el último frame (para el tope de fps)
_hook_installed = False  # ¿ya se enganchó el progreso de ComfyUI?
_hook_warned = False  # ¿ya se anotó un fallo del enganche? (solo se anota el primero)


def _get_loop():  # devuelve el bucle de eventos del servidor de ComfyUI (o None)
    try:  # fuera de ComfyUI (pruebas) no existe
        from server import PromptServer  # servidor de ComfyUI
        return PromptServer.instance.loop  # su bucle de eventos asíncrono
    except Exception:  # si no está disponible...
        return None  # ...no hay a quién avisar


def _post(message):  # entrega un mensaje al servidor SIN esperar (se puede llamar desde cualquier hilo)
    loop = _get_loop()  # bucle del servidor
    if loop is None or loop.is_closed():  # si no hay servidor...
        return  # ...no hay nadie a quien avisar (no es un error)
    loop.call_soon_threadsafe(_broadcast_now, message)  # se programa en el servidor y se sigue de inmediato


def publish_history(added, removed):  # avisa que el historial cambió (la llama el nodo)
    try:  # todo va protegido: el workflow nunca debe enterarse de un fallo aquí
        if not added and not removed:  # si no cambió nada...
            return  # ...no se avisa
        _post({"v": PROTOCOL_VERSION, "type": "history_changed", "added": added, "removed": removed})  # aviso a las pestañas
    except Exception as err:  # si algo falla...
        wp_logger.error(f"No pude anunciar el cambio de historial: {err}", COMPONENT)  # ...solo se anota en el log


def _notify_discord(message):  # avisos de las tareas de Discord (se llaman desde su hilo en segundo plano)
    message["v"] = PROTOCOL_VERSION  # versión del protocolo
    _post(message)  # se reparte a las pestañas sin esperar


def publish_error(message, node_id=None):  # avisa al visor de un problema del nodo (ej. no se pudo guardar la imagen)
    try:  # igual que arriba: nunca debe afectar al workflow
        _post({  # mensaje de error para las pestañas
            "v": PROTOCOL_VERSION,  # versión del protocolo
            "type": "node_error",  # tipo de mensaje
            "node_id": None if node_id is None else str(node_id),  # nodo que tuvo el problema
            "message": str(message)[:300],  # texto corto (se recorta por si es larguísimo)
        })  # fin del mensaje
    except Exception:  # si hasta esto falla...
        pass  # ...no hay nada más que hacer


def _broadcast_now(message):  # pone un mensaje en la cola de cada pestaña (corre en el hilo del servidor)
    for ws in list(_clients):  # por cada pestaña conectada...
        _enqueue(ws, message)  # ...se encola


def _enqueue(ws, message):  # encola un mensaje para una pestaña; si va muy atrasada, la desconecta
    queue = _clients.get(ws)  # cola de esa pestaña
    if queue is None:  # si ya no está conectada...
        return  # ...nada que hacer
    try:  # se intenta encolar sin esperar
        queue.put_nowait(message)  # entra en la cola
    except asyncio.QueueFull:  # la pestaña no está leyendo lo bastante rápido...
        wp_logger.info("Una pestaña del visor iba muy atrasada; se desconecta (se reconectará sola).", COMPONENT)  # aviso
        asyncio.ensure_future(_drop(ws))  # se desconecta sin frenar a las demás


async def _drop(ws):  # desconecta una pestaña problemática
    _clients.pop(ws, None)  # se quita de la lista
    _frame_pending.discard(ws)  # y su aviso de frame pendiente (si lo había)
    try:  # se intenta cerrar
        await ws.close(code=1013)  # 1013 = "intenta de nuevo más tarde"
    except Exception:  # si ya estaba rota...
        pass  # ...no importa


async def _writer(ws, queue):  # tarea que envía a UNA pestaña sus mensajes, en orden
    try:  # se atiende la cola
        while True:  # para siempre (hasta que se cancele)
            message = await queue.get()  # espera el siguiente mensaje
            if message is _FRAME_TICK:  # si es el aviso de "hay un frame nuevo"...
                _frame_pending.discard(ws)  # ...ya no hay aviso pendiente para esta pestaña
                message = _latest_frame  # ...y se manda el frame MÁS NUEVO (los intermedios se saltan: así nunca se llena la cola)
                if message is None:  # si ya no hay frame (se limpió)...
                    continue  # ...no hay nada que mandar
            await asyncio.wait_for(ws.send_json(message), SEND_TIMEOUT)  # lo envía con límite de tiempo
    except asyncio.CancelledError:  # cuando la pestaña se va, se cancela esta tarea...
        raise  # ...y se deja terminar
    except Exception:  # pestaña lenta o rota...
        await _drop(ws)  # ...se desconecta (solo ella; las demás siguen)


def _read_running():  # ¿ComfyUI tiene algo ejecutándose o esperando en la cola? (True/False; None si no se pudo saber)
    try:  # fuera de ComfyUI (pruebas), o si ComfyUI cambia esta parte, no debe romper nada
        from server import PromptServer  # servidor de ComfyUI
        return PromptServer.instance.prompt_queue.get_tasks_remaining() > 0  # tareas en ejecución + pendientes
    except Exception:  # si no está disponible...
        return None  # ...no se sabe


def _read_running_id():  # id del prompt que ComfyUI está ejecutando ahora (o None)
    try:  # fuera de ComfyUI, o si cambia su API, no debe romper nada
        from server import PromptServer  # servidor de ComfyUI
        running, _queued = PromptServer.instance.prompt_queue.get_current_queue_volatile()  # lectura rápida y segura (sin copiar toda la cola)
        for item in running:  # lo que está corriendo (normalmente uno solo)
            return str(item[1])  # el segundo dato de cada tarea es su prompt_id
        return None  # nada corriendo
    except Exception:  # si no está disponible...
        return None  # ...no se sabe


async def _exec_watcher():  # vigila la cola de ComfyUI y avisa a las pestañas cuando pasa de "libre" a "ejecutando" y viceversa
    global _exec_running, _exec_prompt_id, _exec_task  # estado compartido
    try:  # protegido: un fallo aquí nunca debe afectar a ComfyUI
        while _clients:  # solo trabaja mientras haya pestañas abiertas
            running = _read_running()  # estado actual
            prompt_id = _read_running_id() if running else None  # qué prompt es (si hay uno corriendo)
            if running is not None and (running != _exec_running or prompt_id != _exec_prompt_id):  # si cambió el estado o el prompt desde el último aviso...
                _exec_running = running  # ...se recuerda
                _exec_prompt_id = prompt_id  # ...y también el prompt
                _broadcast_now({"v": PROTOCOL_VERSION, "type": "exec", "running": running, "prompt_id": prompt_id})  # ...y se avisa a todas las pestañas
            await asyncio.sleep(EXEC_POLL_SECONDS)  # espera antes de volver a mirar
    except asyncio.CancelledError:  # si se cancela...
        raise  # ...se deja terminar
    except Exception as err:  # cualquier otro fallo...
        wp_logger.error(f"El vigilante de ejecución se detuvo: {err}", COMPONENT)  # ...se anota (el visor simplemente no mostrará el ícono)
    finally:  # al terminar por lo que sea...
        _exec_task = None  # ...queda libre para arrancar de nuevo con la próxima pestaña


def _ensure_exec_watcher():  # arranca el vigilante si no está corriendo
    global _exec_task  # tarea compartida
    if _exec_task is None or _exec_task.done():  # si no hay uno vivo...
        _exec_task = asyncio.ensure_future(_exec_watcher())  # ...se arranca en el bucle del servidor


def _publish_frame_now(message):  # reparte un frame a las pestañas (corre en el hilo del servidor)
    global _latest_frame  # el frame más nuevo
    _latest_frame = message  # reemplaza al anterior (aunque nadie lo haya recibido todavía)
    for ws in list(_clients):  # por cada pestaña...
        if ws not in _frame_pending:  # ...si todavía no tiene un aviso esperando...
            _frame_pending.add(ws)  # ...se anota...
            _enqueue(ws, _FRAME_TICK)  # ...y se le deja UN aviso (no el frame): así la cola de mensajes nunca se llena de frames


def _encode_frame(pil_image, max_size):  # convierte el frame de ComfyUI en un JPEG liviano (texto data:...)
    from PIL import Image  # Pillow (ya lo usa ComfyUI)
    side = LIVE_MAX_SIDE  # lado máximo que queremos mandar
    if max_size:  # si ComfyUI indica su propio límite (--preview-size)...
        side = min(side, int(max_size))  # ...nunca se manda más grande que eso
    width, height = pil_image.size  # tamaño del frame original
    scale = min(1.0, side / max(width, height))  # cuánto hay que reducirlo (nunca se agranda)
    small = pil_image  # por defecto, tal cual
    if scale < 1.0:  # si hay que reducirlo...
        small = pil_image.resize((max(1, round(width * scale)), max(1, round(height * scale))), Image.BILINEAR)  # se crea una copia reducida (la imagen de ComfyUI no se toca)
    if small.mode != "RGB":  # JPEG necesita RGB
        small = small.convert("RGB")  # se convierte
    buffer = io.BytesIO()  # archivo en memoria
    small.save(buffer, format="JPEG", quality=LIVE_JPEG_QUALITY)  # se codifica
    return "data:image/jpeg;base64," + base64.b64encode(buffer.getvalue()).decode("ascii")  # como texto, listo para el navegador


def _on_progress(registry, args, kwargs):  # se llama en cada avance de un sampler (en el hilo de ejecución de ComfyUI): trabajo mínimo
    global _last_frame_at  # cuándo se mandó el último frame
    if not _clients:  # sin pestañas abiertas...
        return  # ...no se hace nada
    image = args[3] if len(args) > 3 else kwargs.get("image")  # el frame de preview (o None si el sampler no lo trae)
    if not image:  # sin frame...
        return  # ...nada que mandar
    now = time.monotonic()  # reloj
    if now - _last_frame_at < 1.0 / LIVE_FPS:  # si es demasiado pronto desde el último...
        return  # ...se salta ANTES de codificar (así casi no cuesta nada)
    _last_frame_at = now  # se anota (aunque falle la codificación, para no reintentar en cada paso)
    node_id = args[0] if len(args) > 0 else kwargs.get("node_id")  # nodo que está samplando
    value = args[1] if len(args) > 1 else kwargs.get("value", 0)  # paso actual
    max_value = args[2] if len(args) > 2 else kwargs.get("max_value", 0)  # pasos totales
    try:  # el id que ve el usuario (si el nodo está dentro de un grupo, ComfyUI lo traduce)
        display_id = registry.dynprompt.get_display_node_id(node_id)  # id para mostrar
    except Exception:  # si no se puede...
        display_id = node_id  # ...se usa el real
    max_size = image[2] if len(image) > 2 else None  # límite de tamaño que usa ComfyUI
    message = {  # mensaje para las pestañas
        "v": PROTOCOL_VERSION,  # versión del protocolo
        "type": "live_frame",  # tipo de mensaje
        "prompt_id": str(registry.prompt_id),  # a qué prompt pertenece
        "node_id": str(display_id),  # nodo que samplea
        "step": int(value),  # paso actual
        "total": int(max_value),  # pasos totales
        "image": _encode_frame(image[1], max_size),  # el frame ya como JPEG
    }  # fin del mensaje
    loop = _get_loop()  # bucle del servidor
    if loop is None or loop.is_closed():  # si no hay servidor...
        return  # ...nadie a quien avisar
    loop.call_soon_threadsafe(_publish_frame_now, message)  # se entrega al servidor SIN esperar (esto corre en otro hilo)


def install_progress_hook():  # engancha el progreso de ComfyUI (se llama una vez al registrar las rutas)
    global _hook_installed  # para no engancharlo dos veces
    if _hook_installed:  # si ya está...
        return  # ...nada que hacer
    try:  # si ComfyUI cambia estas piezas internas, el preview se desactiva y todo lo demás sigue igual
        from comfy_execution.progress import ProgressRegistry  # el registro de progreso de ComfyUI
        original = ProgressRegistry.update_progress  # el método original

        def patched(self, *args, **kwargs):  # el método nuevo: hace lo mismo que el original y además avisa a Watch Point
            result = original(self, *args, **kwargs)  # PRIMERO lo de ComfyUI, tal cual (si esto falla, falla igual que siempre)
            global _hook_warned  # para anotar solo el primer fallo
            try:  # lo nuestro va protegido: nunca debe llegar una excepción al sampler
                _on_progress(self, args, kwargs)  # se manda el frame al visor
            except Exception as err:  # si algo falla...
                if not _hook_warned:  # ...solo la primera vez...
                    _hook_warned = True  # ...se anota...
                    wp_logger.error(f"El preview en vivo falló (se sigue sin él): {err}", COMPONENT)  # ...en el log
            return result  # se devuelve lo que devolvió ComfyUI

        ProgressRegistry.update_progress = patched  # se reemplaza a nivel de clase (así sobrevive aunque ComfyUI reinstale sus hooks)
        _hook_installed = True  # ya está
    except Exception as err:  # si no se pudo enganchar...
        wp_logger.error(f"No pude enganchar el progreso de ComfyUI (el preview en vivo queda desactivado): {err}", COMPONENT)  # ...se anota


def _origin_denied(request):  # rechaza peticiones que vengan de otro sitio web
    origin = request.headers.get("Origin")  # de dónde viene (si el navegador lo informa)
    if origin and urlparse(origin).netloc != request.headers.get("Host"):  # si es de otro origen...
        return web.Response(status=403, text="Origen no permitido.")  # ...se rechaza
    return None  # permitido


def _write_denied(request):  # protecciones extra para las rutas que BORRAN (mismo patrón que el editor de personajes)
    if request.headers.get("X-Watchpoint") != "1":  # exige una cabecera propia (un sitio externo no puede mandarla sin permiso)
        return web.json_response({"error": "Falta la cabecera X-Watchpoint."}, status=403)  # si falta, se rechaza
    denied = _origin_denied(request)  # y además el origen debe ser el mismo
    if denied is not None:  # si es otro origen...
        return web.json_response({"error": "Origen no permitido."}, status=403)  # ...se rechaza
    return None  # permitido


# ---------------------------------------------------------------------------
# Rutas HTTP
# ---------------------------------------------------------------------------
async def viewer_page(request):  # GET /gmorks/watchpoint/ -> la página del visor
    if not os.path.isfile(_VIEWER_FILE):  # si falta el archivo HTML...
        return web.Response(status=404, text="Falta watchpoint/viewer/index.html")  # ...error claro
    return web.FileResponse(_VIEWER_FILE, headers={"Cache-Control": "no-store"})  # se envía sin caché (para ver cambios al editarlo)


async def state_route(request):  # GET /gmorks/watchpoint/state -> resumen (útil para depurar)
    denied = _origin_denied(request)  # primero la protección de origen
    if denied is not None:  # si no está permitido...
        return denied  # ...se rechaza
    return web.json_response({"v": PROTOCOL_VERSION, "clients": len(_clients), "history": history.info(), "running": _exec_running, "prompt_id": _exec_prompt_id})  # estado en JSON


async def history_route(request):  # GET /gmorks/watchpoint/history -> lista completa del historial
    denied = _origin_denied(request)  # protección de origen
    if denied is not None:  # si no está permitido...
        return denied  # ...se rechaza
    return web.json_response({"v": PROTOCOL_VERSION, "history": history.list_public()})  # lista en JSON


async def image_route(request):  # GET /gmorks/watchpoint/image?id=...&kind=full|thumb -> imagen o miniatura
    denied = _origin_denied(request)  # protección de origen
    if denied is not None:  # si no está permitido...
        return denied  # ...se rechaza
    entry_id = request.query.get("id", "")  # id pedido (solo se busca en el índice; nunca se usa como ruta)
    if request.query.get("kind") == "thumb":  # si piden la miniatura...
        loop = asyncio.get_running_loop()  # bucle del servidor
        path = await loop.run_in_executor(None, history.ensure_thumb, entry_id)  # se genera fuera del hilo principal
    else:  # si piden la imagen completa...
        path = history.get_path(entry_id)  # ruta guardada en el índice
    if not path or not os.path.isfile(path):  # si no existe (o ya se borró)...
        return web.Response(status=404, text="Imagen no encontrada.")  # ...404
    response = web.FileResponse(path, headers={"Cache-Control": "private, max-age=86400, immutable"})  # el id es único por sesión: se puede cachear
    response.content_type = "image/webp" if request.query.get("kind") == "thumb" else "image/png"  # tipo explícito (no depender de adivinarlo por la extensión)
    return response  # se envía


async def text_route(request):  # GET /gmorks/watchpoint/text?id=... -> texto (opt_signal_text) de esa imagen
    denied = _origin_denied(request)  # protección de origen
    if denied is not None:  # si no está permitido...
        return denied  # ...se rechaza
    text = history.get_text(request.query.get("id", ""))  # texto guardado (o None)
    if text is None:  # si el id no existe...
        return web.json_response({"error": "No encontrado."}, status=404)  # ...404
    return web.json_response({"text": text})  # el texto


async def delete_route(request):  # POST /gmorks/watchpoint/history/delete {"ids": [...]} -> borra imágenes del historial
    denied = _write_denied(request)  # protecciones de escritura
    if denied is not None:  # si no pasa...
        return denied  # ...se rechaza
    raw = await request.read()  # cuerpo de la petición
    if len(raw) > MAX_JSON_BODY:  # si es demasiado grande...
        return web.json_response({"error": "Petición demasiado grande."}, status=413)  # ...se rechaza
    try:  # se interpreta
        ids = json.loads(raw.decode("utf-8")).get("ids")  # lista de ids
    except (UnicodeDecodeError, ValueError, AttributeError):  # si no es JSON válido...
        return web.json_response({"error": "JSON no válido."}, status=400)  # ...error claro
    if not isinstance(ids, list) or len(ids) > MAX_DELETE_IDS:  # debe ser una lista razonable...
        return web.json_response({"error": "Lista de ids no válida."}, status=400)  # ...si no, error
    loop = asyncio.get_running_loop()  # bucle del servidor
    removed = await loop.run_in_executor(None, history.delete, ids)  # se borra fuera del hilo principal
    if removed:  # si se borró algo...
        _broadcast_now({"v": PROTOCOL_VERSION, "type": "history_changed", "added": [], "removed": removed})  # se avisa a TODAS las pestañas
    return web.json_response({"removed": removed})  # resultado


def _interrupt_if_running(prompt_id):  # pide a ComfyUI interrumpir ESE prompt, solo si sigue corriendo (atómico)
    from server import PromptServer  # servidor de ComfyUI
    return PromptServer.instance.prompt_queue.interrupt_if_running(prompt_id)  # True solo si ese prompt estaba corriendo y se le pidió parar


async def cancel_route(request):  # POST /gmorks/watchpoint/cancel {"prompt_id": "..."} -> cancela SOLO esa generación (la cola sigue)
    denied = _write_denied(request)  # mismas protecciones que las rutas que borran
    if denied is not None:  # si no pasa...
        return denied  # ...se rechaza
    raw = await request.read()  # cuerpo de la petición
    if len(raw) > MAX_JSON_BODY:  # si es demasiado grande...
        return web.json_response({"error": "Petición demasiado grande."}, status=413)  # ...se rechaza
    try:  # se interpreta
        prompt_id = json.loads(raw.decode("utf-8")).get("prompt_id")  # prompt que se quiere cancelar
    except (UnicodeDecodeError, ValueError, AttributeError):  # si no es JSON válido...
        return web.json_response({"error": "JSON no válido."}, status=400)  # ...error claro
    if not isinstance(prompt_id, str) or not prompt_id or len(prompt_id) > 100:  # debe ser un texto razonable...
        return web.json_response({"error": "prompt_id no válido."}, status=400)  # ...si no, error
    loop = asyncio.get_running_loop()  # bucle del servidor
    try:  # se intenta
        interrupted = await loop.run_in_executor(None, _interrupt_if_running, prompt_id)  # fuera del hilo principal, por si la cola está ocupada un instante
    except Exception as err:  # si ComfyUI cambió esta parte...
        wp_logger.error(f"No pude cancelar la generación: {err}", COMPONENT)  # ...se anota
        return web.json_response({"error": "No pude cancelar."}, status=500)  # ...y se avisa al visor
    return web.json_response({"interrupted": bool(interrupted)})  # False = ese prompt ya no corría (el visor no asume éxito)


async def discord_status_route(request):  # GET /gmorks/watchpoint/discord/status -> ¿hay webhook configurado? (nunca devuelve la URL)
    denied = _origin_denied(request)  # protección de origen
    if denied is not None:  # si no está permitido...
        return denied  # ...se rechaza
    return web.json_response(discord_send.status())  # estado público


async def discord_send_route(request):  # POST /gmorks/watchpoint/discord/send {"ids": [...]} -> inicia el envío en segundo plano
    denied = _write_denied(request)  # protecciones de escritura (enviar a Discord es irreversible)
    if denied is not None:  # si no pasa...
        return denied  # ...se rechaza
    raw = await request.read()  # cuerpo de la petición
    if len(raw) > MAX_JSON_BODY:  # si es demasiado grande...
        return web.json_response({"error": "Petición demasiado grande."}, status=413)  # ...se rechaza
    try:  # se interpreta
        ids = json.loads(raw.decode("utf-8")).get("ids")  # lista de ids
    except (UnicodeDecodeError, ValueError, AttributeError):  # si no es JSON válido...
        return web.json_response({"error": "JSON no válido."}, status=400)  # ...error claro
    if not isinstance(ids, list) or not ids or len(ids) > MAX_DELETE_IDS:  # debe ser una lista razonable...
        return web.json_response({"error": "Lista de ids no válida."}, status=400)  # ...si no, error
    try:  # se inicia el envío (vuelve de inmediato; el trabajo corre en otro hilo)
        info = discord_send.start_send(ids, _notify_discord)  # resumen del envío
    except discord_send.DiscordRequestError as err:  # configuración incompleta, nada que enviar, cola llena...
        return web.json_response({"error": err.message}, status=err.status)  # ...mensaje claro
    return web.json_response(info, status=202)  # 202 = aceptado, se está enviando


# ---------------------------------------------------------------------------
# WebSocket
# ---------------------------------------------------------------------------
def _handle_client_message(ws, raw):  # procesa un mensaje que manda el navegador
    try:  # se intenta
        data = json.loads(raw)  # el mensaje es JSON
    except (TypeError, ValueError):  # si no lo es...
        return  # ...se ignora
    if isinstance(data, dict) and data.get("type") == "ping":  # si pide comprobar la conexión...
        _enqueue(ws, {"v": PROTOCOL_VERSION, "type": "pong"})  # se responde (por la cola, para no desordenar)


async def ws_route(request):  # GET /gmorks/watchpoint/ws -> WebSocket del visor
    global _exec_running, _exec_prompt_id  # se va a leer y actualizar el estado compartido
    denied = _origin_denied(request)  # primero la protección de origen
    if denied is not None:  # si no está permitido...
        return denied  # ...se rechaza
    ws = web.WebSocketResponse(heartbeat=20.0, max_msg_size=65536)  # conexión con latido cada 20 s y mensajes pequeños
    await ws.prepare(request)  # se completa el saludo del WebSocket
    running = _read_running()  # estado actual de ComfyUI (para la bienvenida de esta pestaña)
    if not _clients:  # si es la primera pestaña abierta...
        _exec_running = bool(running)  # ...el vigilante parte de lo que hay ahora (así no manda un aviso repetido)
        _exec_prompt_id = _read_running_id() if running else None  # ...también el prompt en curso
    queue = asyncio.Queue(maxsize=QUEUE_MAX)  # cola de esta pestaña
    _clients[ws] = queue  # esta pestaña ya recibe avisos
    _ensure_exec_watcher()  # se asegura de que alguien vigile la cola mientras haya pestañas abiertas
    writer = asyncio.ensure_future(_writer(ws, queue))  # su escritor propio
    try:  # se atiende a la pestaña
        _enqueue(ws, {"v": PROTOCOL_VERSION, "type": "connected", "history": history.list_public(), "discord": discord_send.status(), "running": bool(running), "prompt_id": _read_running_id() if running else None})  # bienvenida con todo el historial, el estado de Discord y si ComfyUI ya está ejecutando
        async for msg in ws:  # por cada mensaje que llegue...
            if msg.type == WSMsgType.TEXT:  # si es texto...
                _handle_client_message(ws, msg.data)  # ...se procesa
            elif msg.type == WSMsgType.ERROR:  # si hubo un error de conexión...
                break  # ...se termina
    except Exception as err:  # cualquier fallo de esta pestaña...
        wp_logger.error(f"Error en una conexión del visor: {err}", COMPONENT)  # ...se anota y no afecta a nadie más
    finally:  # pase lo que pase...
        _clients.pop(ws, None)  # ...la pestaña se quita de la lista
        _frame_pending.discard(ws)  # ...y su aviso de frame pendiente
        writer.cancel()  # ...y su escritor se detiene
    return ws  # fin de la conexión


async def _close_all():  # cierra todas las pestañas conectadas
    for ws in list(_clients):  # por cada pestaña...
        try:  # se intenta
            await ws.close(code=1001)  # se cierra avisando que el servidor se apaga
        except Exception:  # si falla...
            pass  # ...no importa, se está apagando
    _clients.clear()  # lista vacía


def shutdown():  # limpieza al apagar ComfyUI (la llama el nodo)
    try:  # se intenta
        loop = _get_loop()  # bucle del servidor
        if loop is not None and not loop.is_closed():  # si sigue vivo...
            asyncio.run_coroutine_threadsafe(_close_all(), loop)  # se cierran las pestañas sin esperar
    except Exception:  # si falla...
        pass  # ...no pasa nada al apagar


def register(routes):  # registra las rutas en el servidor de ComfyUI (se llama una vez al importar el paquete)
    try:  # preparar el historial (crea la sesión y borra las anteriores) nunca debe impedir que cargue el resto
        history.init()  # al arrancar ComfyUI: sesión nueva y limpieza de las viejas
    except Exception as err:  # si falla...
        wp_logger.error(f"No pude iniciar el historial: {err}", COMPONENT)  # ...se anota
    routes.get(PREFIX)(viewer_page)  # /gmorks/watchpoint
    routes.get(PREFIX + "/")(viewer_page)  # /gmorks/watchpoint/ (con diagonal final)
    routes.get(PREFIX + "/state")(state_route)  # resumen
    routes.get(PREFIX + "/history")(history_route)  # lista del historial
    routes.get(PREFIX + "/image")(image_route)  # imagen o miniatura
    routes.get(PREFIX + "/text")(text_route)  # texto de una imagen
    routes.post(PREFIX + "/history/delete")(delete_route)  # borrar imágenes
    routes.get(PREFIX + "/discord/status")(discord_status_route)  # ¿Discord configurado?
    routes.post(PREFIX + "/discord/send")(discord_send_route)  # enviar imágenes a Discord
    routes.post(PREFIX + "/cancel")(cancel_route)  # cancelar la generación en curso
    install_progress_hook()  # engancha el progreso de ComfyUI para el preview en vivo (si falla, solo se desactiva el preview)
    routes.get(PREFIX + "/ws")(ws_route)  # WebSocket