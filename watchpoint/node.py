"""Nodo Watch Point de ComfyUI y su registro (API V1).

Extraído de `watch_point.py` (Etapa 5 del plan de refactor) sin cambios de
comportamiento. Aquí viven:

  - `ShutdownRegistry` / `shutdown_registry`: registro global para limpiar los
    nodos al apagar sin usar `atexit`.
  - `WatchPoint`: el nodo V1 que muestra la previsualización flotante y la web.
  - `NODE_CLASS_MAPPINGS` / `NODE_DISPLAY_NAME_MAPPINGS`: registro del nodo
    (claves y nombres visibles intocables).
  - `cleanup_all_watchpoints`: función de limpieza global expuesta a la suite.

El visor web vive en `web_bridge.py` + `viewer/index.html` (Etapa W1); el logging
en `logger.py`. La antigua ventana Tkinter (`windows.py`, `dialogs.py`, `settings.py`) fue retirada.
"""

import os
import time
import uuid  # para nombres de archivo únicos aunque haya varios Watch Point a la vez
import numpy as np
from PIL import Image
import folder_paths
from .logger import wp_logger  # logger estructurado de Watch Point
from . import web_bridge  # puente hacia el visor web (reemplaza a Tkinter)


# Global Shutdown Registry
class ShutdownRegistry:
    """Global registry to handle shutdown without atexit"""
    _instance = None
    _nodes = []
    _shutdown_called = False
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(ShutdownRegistry, cls).__new__(cls)
        return cls._instance
    
    def register(self, node):
        """Register a node for cleanup"""
        if not self._shutdown_called:
            self._nodes.append(node)
    
    def shutdown_all(self):
        """Shutdown all registered nodes"""
        if self._shutdown_called:
            return
        self._shutdown_called = True
        
        wp_logger.info(f"Cleaning up {len(self._nodes)} nodes...", "ShutdownRegistry")
        for node in self._nodes[:]:
            try:
                if hasattr(node, 'cleanup'):
                    node.cleanup()
            except Exception as e:
                wp_logger.error(f"Error in cleanup: {e}", "ShutdownRegistry")
        self._nodes.clear()

# Create global instance
shutdown_registry = ShutdownRegistry()

# Main ComfyUI Node
class WatchPoint:
    """The main ComfyUI node class."""
    def __init__(self):
        # Register for cleanup
        shutdown_registry.register(self)

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "images": ("IMAGE",),
                "floating_preview": ("BOOLEAN", {"default": True}),
                "monitor_preview": ("BOOLEAN", {"default": True}),
            },
            "optional": {"opt_signal_text": ("STRING", {"forceInput": True, "multiline": True})},
            "hidden": {"unique_id": "UNIQUE_ID"},  # id de este nodo en el grafo (entrada oculta, no se ve en el nodo)
        }

    RETURN_TYPES = ("IMAGE",)
    FUNCTION = "watch"
    OUTPUT_NODE = True
    CATEGORY = "Gmorks/Watchpoint"

    def watch(self, images, floating_preview=True, monitor_preview=True, opt_signal_text=None, unique_id=None):
        """Guarda las imágenes y avisa al visor web (monitor_preview) y/o a la ventana flotante JS."""
        need_files = floating_preview or monitor_preview  # ¿alguien va a necesitar los archivos?
        files = []  # archivos guardados (vacío si no hacen falta o si falla el guardado)
        if need_files:  # si alguien los necesita...
            try:  # ...se guardan UNA sola vez para los dos destinos
                files = self._prepare_preview(images)  # guarda los PNG temporales
            except Exception as err:  # disco lleno, permisos, tensor raro...
                wp_logger.error(f"No pude guardar la previsualización: {err}", "WatchPoint")  # se anota en el log
                web_bridge.publish_error(f"No pude guardar la imagen: {err}", unique_id)  # y se avisa al visor
                # El workflow NO se detiene: Watch Point es un observador, no puede romper la generación.

        if monitor_preview and files:  # si el visor web está activado y hay archivos...
            try:  # ...se anuncia la imagen (no espera respuesta de nadie)
                web_bridge.publish_image(  # llamada al puente
                    files,  # archivos temporales guardados
                    width=int(images.shape[2]),  # ancho del tensor [lote, alto, ancho, canales]
                    height=int(images.shape[1]),  # alto del tensor
                    node_id=unique_id,  # qué nodo Watch Point la mandó
                    text=opt_signal_text,  # texto opcional para el panel lateral
                )  # fin de la llamada
            except Exception as err:  # cualquier problema al anunciar...
                wp_logger.error(f"No pude anunciar la imagen al visor: {err}", "WatchPoint")  # ...solo se anota

        # If monitor_preview is False, we do NOTHING: the viewer keeps showing its last image.

        ui_images = files if floating_preview else []  # la ventana flotante JS solo recibe si está activada

        return {"ui": {"images": ui_images}, "result": (images,)}

    def _prepare_preview(self, images):
        """Creates temporary files for ComfyUI's floating preview."""
        import time
        output_dir = folder_paths.get_temp_directory()
        results = []
        for i, tensor in enumerate(images):
            array = 255.0 * tensor.cpu().numpy()
            img = Image.fromarray(np.clip(array, 0, 255).astype(np.uint8))
            ts = int(time.time() * 1000)
            filename = f"watchpoint_{ts}_{uuid.uuid4().hex[:6]}_{i}.png"  # el trozo aleatorio evita choques entre nodos
            img.save(os.path.join(output_dir, filename), compress_level=4)
            results.append({"filename": filename, "subfolder": "", "type": "temp"})
        return results

    def cleanup(self):
        """Cleanup of WatchPoint node without using atexit"""
        web_bridge.shutdown()  # cierra las pestañas del visor conectadas
    
    def get_logs(self, level=None, component=None):
        """Get system logging logs"""
        return wp_logger.get_logs(level, component)
    
    def clear_logs(self):
        """Clear all logs"""
        wp_logger.clear_logs()
        wp_logger.info("Logs cleared", "WatchPoint")

# Node Registration
NODE_CLASS_MAPPINGS = {"WatchPoint": WatchPoint}
NODE_DISPLAY_NAME_MAPPINGS = {"WatchPoint": "👁️ Watch Point"}

# Global Shutdown Function
def cleanup_all_watchpoints():
    """Function to clean up all WatchPoint nodes without using atexit"""
    shutdown_registry.shutdown_all()

# Add the function to the module so it's available
__all__ = ["NODE_CLASS_MAPPINGS", "NODE_DISPLAY_NAME_MAPPINGS", "cleanup_all_watchpoints"]
