"""Envío manual de imágenes del historial a Discord (Etapa W4).

El webhook SOLO vive en el servidor: el navegador manda ids de imágenes y aquí se
lee `discord/config.ini` (el mismo archivo del nodo Preview Image (Discord), sin
duplicar la configuración). La URL nunca sale hacia el navegador ni a los logs.

Escalera de envío (se baja un escalón solo si el anterior no cabe o Discord responde
413 "demasiado grande"). El workflow se conserva SIEMPRE que exista:

  1. PNG original            -> el workflow va incrustado en el propio PNG.
  2. WebP (calidad config, 60, 40) + workflow.json adjunto.
  3. WebP reducido (75 %, 50 %, 35 %) + workflow.json adjunto.
  4. Solo el workflow.json   -> último recurso: el respaldo no se pierde.

Cada imagen es un mensaje aparte (así el resultado es claro por imagen). Los envíos
se hacen en un hilo en segundo plano, de uno en uno y con pausas, y respetan los
límites de frecuencia de Discord (429). Nada de esto puede bloquear a ComfyUI.
"""

import configparser  # para leer discord/config.ini
import io  # para codificar WebP en memoria
import json  # para validar el workflow incrustado
import re  # para validar la URL y limpiar secretos de los mensajes
import secrets  # id de cada tarea de envío
import threading  # candado del contador de tareas
import time  # pausas entre envíos y esperas por límite de frecuencia
from concurrent.futures import ThreadPoolExecutor  # un solo hilo de trabajo en segundo plano

import requests  # peticiones HTTP (ya es dependencia de la suite)
from PIL import Image  # abrir, reducir y codificar imágenes

from ..core import paths as core_paths  # ruta de discord/config.ini
from . import history  # historial de imágenes
from .logger import wp_logger  # log estructurado de Watch Point

COMPONENT = "Discord"  # nombre que aparece en el log

# --- Ajustes internos (no hace falta tocarlos) ---------------------------------------------
OVERHEAD_BYTES = 32 * 1024  # margen para cabeceras del formulario multipart
WEBP_QUALITIES = (None, 60, 40)  # None = la calidad de config.ini; luego se baja
SCALES = (0.75, 0.5, 0.35)  # reducciones de tamaño si el WebP aún no cabe
SCALE_QUALITY = 60  # calidad WebP al reducir tamaño
MAX_TRIES = 3  # reintentos ante errores de red / 5xx / límite de frecuencia
MAX_RATE_WAIT = 30.0  # segundos máximos que se espera si Discord pide frenar
PACE_SECONDS = 0.8  # pausa entre un envío y el siguiente (el webhook admite ~30 por minuto)
MAX_PENDING_JOBS = 5  # tareas de envío en cola como máximo
REQUEST_TIMEOUT = (10, 90)  # (conectar, esperar respuesta) en segundos

_WEBHOOK_RE = re.compile(r"^https://(?:(?:ptb|canary)\.)?discord(?:app)?\.com/api/webhooks/\d+/[\w-]+/?$")  # forma válida de un webhook
_SECRET_RE = re.compile(r"/api/webhooks/\d+/[\w-]+")  # parte de la URL que contiene el token

_executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="wp-discord")  # un solo hilo: envíos en orden y sin pisarse
_pending_lock = threading.Lock()  # protege el contador de tareas
_pending_jobs = 0  # tareas en cola o en curso


class DiscordRequestError(Exception):  # error al pedir un envío (se muestra tal cual en el visor)
    def __init__(self, message, status=400):  # mensaje y código HTTP
        super().__init__(message)  # texto del error
        self.message = message  # para la respuesta JSON
        self.status = status  # código HTTP


def _scrub(text):  # quita el token del webhook de cualquier texto antes de mostrarlo o registrarlo
    return _SECRET_RE.sub("/api/webhooks/<oculto>", str(text))  # la URL completa nunca debe verse


# ---------------------------------------------------------------------------
# Configuración (se lee en cada envío: editar config.ini no requiere reiniciar)
# ---------------------------------------------------------------------------
def load_settings():  # lee discord/config.ini con los mismos nombres de clave que el nodo de Discord
    cfg = configparser.ConfigParser()  # lector de .ini
    try:  # un archivo mal escrito no debe romper nada
        cfg.read(core_paths.package_root() / "discord" / "config.ini", encoding="utf-8")  # mismo archivo que usa el nodo Preview Image (Discord)
    except Exception as err:  # si no se puede leer...
        wp_logger.warning(f"No pude leer discord/config.ini: {_scrub(err)}", COMPONENT)  # ...se anota y se usan valores por defecto
    def num(getter, section, key, default):  # lee un número; si está mal escrito usa el valor por defecto
        try:  # se intenta
            return getter(section, key, fallback=default)  # valor del archivo
        except ValueError:  # si no es un número válido...
            return default  # ...valor por defecto
    return {  # ajustes
        "webhook_url": cfg.get("Discord", "webhook_url", fallback="").strip(),  # URL del webhook (secreta)
        "enable_compression": num(cfg.getboolean, "Fallback", "enable_compression", True),  # ¿se permite WebP?
        "compression_quality": min(100, max(1, num(cfg.getint, "Fallback", "compression_quality", 80))),  # calidad WebP 1-100
        "max_file_size_mb": max(0.1, num(cfg.getfloat, "Fallback", "max_file_size_mb", 8.0)),  # tamaño máximo por mensaje
    }  # fin


def _check_settings(settings):  # devuelve un texto si la configuración no sirve, o None si todo está bien
    url = settings["webhook_url"]  # URL configurada
    if not url:  # si está vacía...
        return "Falta webhook_url en discord/config.ini."  # ...se explica
    if not _WEBHOOK_RE.match(url):  # si no parece un webhook de Discord...
        return "La webhook_url de discord/config.ini no parece un webhook de Discord."  # ...se avisa (sin mostrarla)
    return None  # todo bien


def status():  # estado para el visor (NUNCA incluye la URL)
    settings = load_settings()  # configuración actual
    problem = _check_settings(settings)  # ¿algún problema?
    return {  # resumen público
        "configured": problem is None,  # ¿se puede enviar?
        "problem": problem,  # motivo si no
        "limit_mb": settings["max_file_size_mb"],  # tamaño máximo configurado
        "compression": settings["enable_compression"],  # ¿se permite WebP?
    }  # fin


# ---------------------------------------------------------------------------
# Lectura del workflow incrustado y preparación de candidatos
# ---------------------------------------------------------------------------
def _read_workflow(path):  # saca del PNG el workflow (o, si no hay, el prompt) como bytes JSON
    try:  # el PNG pudo guardarse sin metadatos (--disable-metadata)
        with Image.open(path) as image:  # se abre el PNG del historial
            text = dict(getattr(image, "text", {}) or {})  # textos incrustados
        for key in ("workflow", "prompt"):  # primero el del editor; si no, el del API
            raw = text.get(key)  # texto JSON
            if raw:  # si existe...
                json.loads(raw)  # ...se comprueba que sea JSON válido
                return key, raw.encode("utf-8")  # (tipo, bytes) tal cual se guardó
    except Exception as err:  # cualquier problema leyendo...
        wp_logger.warning(f"No pude leer el workflow del PNG: {_scrub(err)}", COMPONENT)  # ...se anota
    return None, None  # no hay workflow disponible


def _webp_ready(image):  # deja la imagen en un modo que WebP acepte
    if image.mode in ("RGBA", "LA", "PA") or "transparency" in image.info:  # si tiene transparencia...
        return image.convert("RGBA")  # ...se conserva
    return image.convert("RGB")  # si no, RGB normal


def _encode_webp(image, quality):  # codifica WebP en memoria; devuelve bytes o None si no se pudo
    try:  # imágenes muy grandes (>16383 px) fallan en WebP
        buffer = io.BytesIO()  # memoria
        _webp_ready(image).save(buffer, "WEBP", quality=quality, method=4)  # codificación
        return buffer.getvalue()  # bytes
    except Exception:  # si falla...
        return None  # ...se salta este escalón


def _mb(n):  # bytes -> texto legible en MB
    return f"{n / 1048576:.1f} MB"  # un decimal


# ---------------------------------------------------------------------------
# Petición HTTP con reintentos y clasificación del resultado
# ---------------------------------------------------------------------------
def _retry_after(response):  # cuántos segundos pide esperar Discord tras un 429
    try:  # el cuerpo suele traer retry_after
        return float(response.json().get("retry_after", 2.0))  # segundos
    except Exception:  # si no...
        try:  # ...se prueba la cabecera
            return float(response.headers.get("Retry-After", 2.0))  # segundos
        except Exception:  # si tampoco...
            return 2.0  # valor prudente


def _post_message(url, files, content=None):
    """Hace la petición. Devuelve (estado, texto) con estado: ok | too_large | fatal | error."""
    last = "Sin respuesta de Discord."  # último motivo de fallo
    for attempt in range(MAX_TRIES):  # con reintentos
        try:  # se intenta
            response = requests.post(  # petición
                url,  # webhook
                params={"wait": "true"},  # pide respuesta real (así se ven los errores)
                data={"content": content} if content else None,  # texto opcional del mensaje
                files=files,  # archivos adjuntos
                timeout=REQUEST_TIMEOUT,  # tiempos máximos
            )  # fin de la petición
        except requests.RequestException as err:  # error de red...
            last = "Error de red: " + _scrub(err)[:160]  # ...sin exponer el token
            time.sleep(1.5 * (attempt + 1))  # espera creciente
            continue  # reintento
        code = response.status_code  # código HTTP
        if 200 <= code < 300:  # cualquier 2xx = enviado
            return "ok", ""  # éxito
        if code == 413:  # demasiado grande
            return "too_large", ""  # se baja un escalón
        if code == 429:  # límite de frecuencia
            wait = _retry_after(response)  # cuánto esperar
            if wait > MAX_RATE_WAIT:  # si pide esperar demasiado...
                return "error", f"Discord pide esperar {wait:.0f} s (límite de frecuencia)."  # ...se informa
            last = "Límite de frecuencia de Discord."  # motivo por si se agotan los reintentos
            time.sleep(wait + 0.25)  # se espera lo que pide
            continue  # reintento
        if code in (400, 401, 403, 404):  # el webhook o la petición no son válidos: reintentar no sirve
            hint = {401: "webhook no autorizado", 403: "sin permiso", 404: "webhook no existe o fue eliminado", 400: "petición rechazada"}[code]  # motivo
            return "fatal", f"Discord rechazó el envío (HTTP {code}: {hint})."  # sin reintentos
        last = f"Discord respondió HTTP {code}."  # 5xx u otros: se reintenta
        time.sleep(1.5 * (attempt + 1))  # espera creciente
    return "error", last  # se agotaron los reintentos


# ---------------------------------------------------------------------------
# Envío de UNA imagen del historial
# ---------------------------------------------------------------------------
def send_entry(entry_id, settings):  # envía una imagen siguiendo la escalera; devuelve un resultado por imagen
    path = history.get_path(entry_id)  # archivo en el historial
    if not path:  # si ya no existe...
        return {"id": entry_id, "ok": False, "method": "none", "detail": "La imagen ya no está en el historial."}  # ...no hay nada que enviar
    url = settings["webhook_url"]  # webhook (secreto)
    budget = int(settings["max_file_size_mb"] * 1048576) - OVERHEAD_BYTES  # bytes que caben en un mensaje
    stem = f"watchpoint_{entry_id.split('-')[-1].zfill(6)}"  # nombre base de los archivos enviados
    with open(path, "rb") as handle:  # se lee el PNG completo
        original = handle.read()  # bytes originales
    wf_kind, wf_bytes = _read_workflow(path)  # workflow incrustado (si hay)
    wf_name = f"{stem}_{wf_kind}.json" if wf_kind else None  # nombre del adjunto (workflow o prompt)
    allow_webp = settings["enable_compression"]  # ¿se permite WebP?
    quality = settings["compression_quality"]  # calidad configurada
    size_note = f"Pesaba {_mb(len(original))}. "  # texto base de explicación
    state = {"budget": budget}  # presupuesto actual (baja si Discord rechaza por tamaño)

    def attempt(label, image_bytes, name, mime, attach_wf, content=None, force=False):  # intenta UN escalón; devuelve resultado o None si hay que bajar
        total = len(image_bytes or b"") + (len(wf_bytes) if attach_wf and wf_bytes else 0)  # peso del mensaje
        if total > state["budget"] and not force:  # si no cabe en el presupuesto (y no se fuerza)...
            return None  # ...ni se intenta (se baja de escalón)
        files = {}  # adjuntos
        index = 0  # número de adjunto
        if image_bytes:  # si hay imagen...
            files[f"files[{index}]"] = (name, image_bytes, mime)  # ...se adjunta
            index += 1  # siguiente
        if attach_wf and wf_bytes:  # si el workflow va aparte...
            files[f"files[{index}]"] = (wf_name, wf_bytes, "application/json")  # ...se adjunta
        outcome, message = _post_message(url, files, content)  # se envía
        if outcome == "ok":  # enviado
            return {"ok": True, "label": label, "bytes": total}  # éxito
        if outcome == "too_large":  # Discord dijo que pesa demasiado...
            state["budget"] = min(state["budget"], total - 1)  # ...lo siguiente debe pesar menos que esto
            return None  # ...se baja de escalón
        return {"ok": False, "detail": message}  # error que no se arregla bajando de escalón

    def done(result, method, detail, workflow):  # arma el resultado final
        return {"id": entry_id, "ok": result["ok"], "method": method, "detail": detail, "workflow": workflow}  # resultado por imagen

    # --- Escalón 1: PNG original (el workflow ya va incrustado) ---
    if len(original) <= state["budget"] or not allow_webp:  # cabe, o no se permite comprimir (se prueba igual: el servidor puede admitir más)
        result = attempt("png", original, f"{stem}.png", "image/png", False, force=not allow_webp)  # envío (si no se permite comprimir, se intenta aunque pase del límite configurado)
        if result is not None:  # hubo respuesta definitiva...
            if result["ok"]:  # ...enviado
                return done(result, "original", f"Enviada como PNG original ({_mb(result['bytes'])}).", "incrustado" if wf_bytes else "ninguno")  # éxito
            return done(result, "none", result["detail"], "ninguno")  # error no recuperable

    # --- Escalones 2 y 3: WebP y WebP reducido, con el workflow adjunto ---
    if allow_webp:  # solo si se permite comprimir
        try:  # abrir la imagen para recomprimirla
            with Image.open(path) as image:  # se abre el PNG
                image.load()  # se carga completo
                base = image.copy()  # copia independiente
        except Exception as err:  # si no se puede abrir...
            base = None  # ...se salta a lo último
            wp_logger.warning(f"No pude abrir la imagen para recomprimirla: {_scrub(err)}", COMPONENT)  # ...se anota
        if base is not None:  # si se pudo abrir...
            for q in WEBP_QUALITIES:  # calidades de mayor a menor
                q = quality if q is None else min(q, quality)  # nunca más alta que la configurada
                data = _encode_webp(base, q)  # WebP en memoria
                if data is None:  # si no se pudo codificar...
                    break  # ...se pasa a reducir tamaño
                result = attempt(f"webp{q}", data, f"{stem}.webp", "image/webp", True)  # envío con workflow adjunto
                if result is not None:  # respuesta definitiva
                    if result["ok"]:  # enviado
                        wf = "adjunto" if wf_bytes else "ninguno"  # ¿hay workflow adjunto?
                        return done(result, "webp", f"{size_note}Enviada como WebP (calidad {q}, {_mb(result['bytes'])})" + (f" con el workflow adjunto ({wf_name})." if wf_bytes else ", sin workflow disponible."), wf)  # éxito
                    return done(result, "none", result["detail"], "ninguno")  # error no recuperable
            for scale in SCALES:  # reducciones de tamaño
                small = base.resize((max(1, int(base.width * scale)), max(1, int(base.height * scale))), Image.LANCZOS)  # imagen reducida
                data = _encode_webp(small, SCALE_QUALITY)  # WebP en memoria
                if data is None:  # si no se pudo...
                    continue  # ...siguiente reducción
                result = attempt(f"webp{int(scale * 100)}", data, f"{stem}.webp", "image/webp", True)  # envío
                if result is not None:  # respuesta definitiva
                    if result["ok"]:  # enviado
                        wf = "adjunto" if wf_bytes else "ninguno"  # ¿hay workflow adjunto?
                        return done(result, "webp_reducida", f"{size_note}Enviada reducida al {int(scale * 100)} % como WebP ({_mb(result['bytes'])})" + (f" con el workflow adjunto ({wf_name})." if wf_bytes else ", sin workflow disponible."), wf)  # éxito
                    return done(result, "none", result["detail"], "ninguno")  # error no recuperable

    # --- Escalón 4: solo el workflow (el respaldo no se pierde) ---
    if wf_bytes:  # si hay workflow...
        notice = f"⚠️ La imagen ({_mb(len(original))}) es demasiado grande para este webhook: se envía solo el workflow. ({stem}.png)"  # aviso en el mensaje
        result = attempt("workflow", None, None, None, True, content=notice)  # envío sin imagen
        if result is not None and result["ok"]:  # enviado
            return done(result, "solo_workflow", f"{size_note}No cupo ni reducida: se envió solo el workflow ({wf_name}).", "adjunto")  # éxito parcial
        if result is not None:  # error no recuperable
            return done(result, "none", result["detail"], "ninguno")  # fallo
        return {"id": entry_id, "ok": False, "method": "none", "detail": f"{size_note}Ni la imagen ni el workflow caben en el límite de {settings['max_file_size_mb']:g} MB.", "workflow": "ninguno"}  # ni el workflow cabe
    return {"id": entry_id, "ok": False, "method": "none", "detail": f"{size_note}No cupo en el límite de {settings['max_file_size_mb']:g} MB y no hay workflow incrustado que enviar (¿ComfyUI con --disable-metadata?).", "workflow": "ninguno"}  # sin salida


# ---------------------------------------------------------------------------
# Tareas en segundo plano
# ---------------------------------------------------------------------------
def _run_job(job_id, ids, settings, notify):  # corre en el hilo de trabajo: envía las imágenes una por una
    global _pending_jobs  # contador compartido
    results = []  # resultados por imagen
    try:  # pase lo que pase se libera el contador
        total = len(ids)  # cuántas imágenes
        for n, entry_id in enumerate(ids, start=1):  # una por una...
            notify({"type": "discord_progress", "job": job_id, "id": entry_id, "state": "sending", "n": n, "total": total})  # aviso: enviando
            try:  # un fallo de una imagen no detiene a las demás
                result = send_entry(entry_id, settings)  # envío
            except Exception as err:  # error inesperado...
                result = {"id": entry_id, "ok": False, "method": "none", "detail": "Error inesperado: " + _scrub(err)[:160], "workflow": "ninguno"}  # ...se informa
                wp_logger.error(f"Envío a Discord falló: {_scrub(err)}", COMPONENT)  # ...y se anota
            state = "sent" if result["ok"] else "failed"  # estado final
            history.mark_discord(entry_id, state, result["detail"])  # se recuerda en el historial (sobrevive a recargar la página)
            results.append(result)  # se guarda
            notify({"type": "discord_progress", "job": job_id, "id": entry_id, "state": state, "n": n, "total": total, "result": result})  # aviso: resultado
            wp_logger.info(f"Discord {state}: {result['detail']}", COMPONENT)  # log (sin secretos)
            if n < total:  # entre un envío y el siguiente...
                time.sleep(PACE_SECONDS)  # ...pausa para respetar el límite de frecuencia
        sent = sum(1 for r in results if r["ok"])  # cuántas salieron bien
        notify({"type": "discord_done", "job": job_id, "sent": sent, "failed": len(results) - sent, "results": results})  # aviso final
    except Exception as err:  # fallo general...
        wp_logger.error(f"La tarea de envío a Discord falló: {_scrub(err)}", COMPONENT)  # ...se anota
        notify({"type": "discord_done", "job": job_id, "sent": 0, "failed": len(ids), "results": results, "error": "Error interno al enviar."})  # ...y se avisa
    finally:  # siempre...
        with _pending_lock:  # ...se libera el contador
            _pending_jobs -= 1  # una tarea menos


def start_send(ids, notify):  # pide un envío (se llama desde el servidor web; vuelve de inmediato)
    global _pending_jobs  # contador compartido
    settings = load_settings()  # configuración actual
    problem = _check_settings(settings)  # ¿se puede enviar?
    if problem:  # si no...
        raise DiscordRequestError(problem, 400)  # ...se explica
    clean = []  # ids válidos, sin repetir y en el orden pedido
    for entry_id in ids:  # por cada id pedido...
        if isinstance(entry_id, str) and entry_id not in clean and history.get_path(entry_id):  # ...solo si existe en el historial
            clean.append(entry_id)  # se acepta
    if not clean:  # si no queda ninguno...
        raise DiscordRequestError("Ninguna de las imágenes pedidas sigue en el historial.", 404)  # ...se avisa
    with _pending_lock:  # bloqueo
        if _pending_jobs >= MAX_PENDING_JOBS:  # si hay demasiadas tareas en cola...
            raise DiscordRequestError("Hay demasiados envíos en cola; espera a que terminen.", 429)  # ...se rechaza
        _pending_jobs += 1  # una tarea más
    job_id = secrets.token_hex(4)  # id de la tarea
    try:  # se manda al hilo de trabajo
        _executor.submit(_run_job, job_id, clean, settings, notify)  # segundo plano
    except Exception:  # si no se pudo...
        with _pending_lock:  # ...se libera el contador
            _pending_jobs -= 1  # una tarea menos
        raise DiscordRequestError("No pude iniciar el envío.", 500)  # ...y se avisa
    return {"job": job_id, "count": len(clean), "skipped": len(ids) - len(clean)}  # resumen para el visor
