"""Registro unificado de la suite GmorksNodes.

Todos los mensajes salen con el prefijo [GmorksNodes] para poder identificarlos
(o silenciarlos) de una sola vez. Los mensajes de depuración se activan con la
variable de entorno GMORKS_DEBUG (1/true/yes/on) antes de arrancar ComfyUI;
los demás niveles se imprimen siempre.

Solo usa la librería estándar.
"""
import os  # para leer la variable de entorno que activa la depuración

PREFIX = "[GmorksNodes]"  # prefijo único de toda la suite


def _flag(name: str) -> bool:
    """Devuelve True si la variable de entorno `name` está activada (1/true/yes/on)."""
    return os.environ.get(name, "").strip().lower() in ("1", "true", "yes", "on")


# Interruptor central de depuración (se lee una sola vez, al importar el módulo).
DEBUG = _flag("GMORKS_DEBUG")


def _emit(level: str, message: str) -> None:
    """Imprime un mensaje con el prefijo de la suite y, si aplica, su nivel."""
    if level:
        print(f"{PREFIX} {level}: {message}")  # con nivel (WARNING/ERROR/DEBUG)
    else:
        print(f"{PREFIX} {message}")  # informativo, sin nivel


def debug(message: str) -> None:
    """Mensaje de depuración: solo se imprime si GMORKS_DEBUG está activo."""
    if DEBUG:
        _emit("DEBUG", message)


def info(message: str) -> None:
    """Mensaje informativo: se imprime siempre."""
    _emit("", message)


def warning(message: str) -> None:
    """Aviso: se imprime siempre."""
    _emit("WARNING", message)


def error(message: str) -> None:
    """Error: se imprime siempre."""
    _emit("ERROR", message)
