"""Registro estructurado del nodo Watch Point.

Guarda una lista de mensajes en memoria (consultable desde el nodo) y emite por
consola los avisos y errores con el log unificado de la suite.
"""
import time  # para la marca de tiempo de cada entrada

from ..core import logging as log  # log unificado de la suite (prefijo [GmorksNodes])


class WatchPointLogger:
    """Structured logging system for WatchPoint"""

    def __init__(self):
        """Inicializa el registro: activo, nivel INFO y hasta 100 entradas en memoria."""
        self.enabled = True
        self.log_level = "INFO"  # DEBUG, INFO, WARNING, ERROR
        self.logs = []
        self.max_logs = 100

    def log(self, level, message, component="WatchPoint"):
        """Registra un mensaje con su nivel y componente; los avisos/errores van a consola."""
        if not self.enabled:
            return

        # Check log level
        levels = {"DEBUG": 0, "INFO": 1, "WARNING": 2, "ERROR": 3}
        if levels.get(level, 1) < levels.get(self.log_level, 1):
            return

        timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
        log_entry = {
            "timestamp": timestamp,
            "level": level,
            "component": component,
            "message": message
        }

        self.logs.append(log_entry)

        # Keep only the latest logs
        if len(self.logs) > self.max_logs:
            self.logs.pop(0)

        # Always print errors and warnings through the suite log
        if level == "ERROR":
            log.error(f"WatchPoint [{timestamp}] {level}: {message}")
        elif level == "WARNING":
            log.warning(f"WatchPoint [{timestamp}] {level}: {message}")

    def debug(self, message, component="WatchPoint"):
        """Registra un mensaje de nivel DEBUG."""
        self.log("DEBUG", message, component)

    def info(self, message, component="WatchPoint"):
        """Registra un mensaje de nivel INFO."""
        self.log("INFO", message, component)

    def warning(self, message, component="WatchPoint"):
        """Registra un mensaje de nivel WARNING."""
        self.log("WARNING", message, component)

    def error(self, message, component="WatchPoint"):
        """Registra un mensaje de nivel ERROR."""
        self.log("ERROR", message, component)

    def get_logs(self, level=None, component=None):
        """Get filtered logs by level and component"""
        filtered_logs = self.logs

        if level:
            filtered_logs = [log for log in filtered_logs if log["level"] == level]

        if component:
            filtered_logs = [log for log in filtered_logs if log["component"] == component]

        return filtered_logs

    def clear_logs(self):
        """Clear all logs"""
        self.logs = []


# Create global logger
wp_logger = WatchPointLogger()
