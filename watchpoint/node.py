"""Nodo Watch Point de ComfyUI y su registro (API V1).

Extraído de `watch_point.py` (Etapa 5 del plan de refactor) sin cambios de
comportamiento. Aquí viven:

  - `ShutdownRegistry` / `shutdown_registry`: registro global para limpiar los
    nodos al apagar sin usar `atexit`.
  - `WatchPoint`: el nodo V1 que guarda en el historial (visor web) y alimenta la flotante.
  - `NODE_CLASS_MAPPINGS` / `NODE_DISPLAY_NAME_MAPPINGS`: registro del nodo
    (claves y nombres visibles intocables).
  - `cleanup_all_watchpoints`: función de limpieza global expuesta a la suite.

El visor web vive en `web_bridge.py` + `viewer/index.html` (Etapa W1); el logging
en `logger.py`. La antigua ventana Tkinter (`windows.py`, `dialogs.py`, `settings.py`) fue retirada.
"""

import os
import shutil  # para copiar el PNG del historial a la carpeta temporal (sin volver a codificarlo)
import time
import uuid  # para nombres de archivo únicos aunque haya varios Watch Point a la vez
import numpy as np
from PIL import Image
import folder_paths
from .logger import wp_logger  # logger estructurado de Watch Point
from . import history  # historial de imágenes en disco (W3)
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
            "hidden": {  # entradas ocultas: ComfyUI las rellena solo, no se ven en el nodo
                "unique_id": "UNIQUE_ID",  # id de este nodo en el grafo
                "prompt": "PROMPT",  # el grafo en formato API (para incrustarlo en el PNG)
                "extra_pnginfo": "EXTRA_PNGINFO",  # el workflow del editor (para incrustarlo en el PNG)
            },
        }

    RETURN_TYPES = ("IMAGE",)
    FUNCTION = "watch"
    OUTPUT_NODE = True
    CATEGORY = "Gmorks/Watchpoint"

    def watch(self, images, floating_preview=True, monitor_preview=True, opt_signal_text=None,
              unique_id=None, prompt=None, extra_pnginfo=None):
        """Guarda las imágenes en el historial (visor web) y/o prepara la ventana flotante JS."""
        entries = []  # imágenes guardadas en el historial (datos públicos)

        if monitor_preview:  # si el visor web está activado...
            try:  # ...todas las imágenes del lote se guardan UNA vez, con workflow incrustado
                entries, removed, error = history.add_batch(  # guardado en disco
                    images,  # el lote completo
                    node_id=unique_id,  # qué nodo Watch Point las mandó
                    text=opt_signal_text,  # texto opcional para el panel lateral
                    prompt=prompt,  # grafo (metadatos)
                    extra_pnginfo=extra_pnginfo,  # workflow (metadatos)
                )  # fin del guardado
                web_bridge.publish_history(entries, removed)  # se anuncia a los navegadores (no espera a nadie)
                if error:  # si falló a la mitad del lote...
                    wp_logger.error(f"No pude guardar todo el lote en el historial: {error}", "WatchPoint")  # ...log
                    web_bridge.publish_error(f"No pude guardar todo el lote: {error}", unique_id)  # ...y aviso al visor
            except Exception as err:  # disco lleno, permisos, tensor raro...
                wp_logger.error(f"No pude guardar en el historial: {err}", "WatchPoint")  # se anota en el log
                web_bridge.publish_error(f"No pude guardar la imagen: {err}", unique_id)  # y se avisa al visor
                # El workflow NO se detiene: Watch Point es un observador, no puede romper la generación.

        # If monitor_preview is False, we do NOTHING: the viewer keeps showing its last image.

        ui_images = []  # lo que recibe la ventana flotante JS (vía /view de ComfyUI)
        if floating_preview:  # si la ventana flotante está activada...
            try:  # ...necesita archivos en la carpeta temporal de ComfyUI
                if entries:  # si ya están en el historial...
                    ui_images = self._copy_to_temp(entries)  # ...se copian (sin volver a codificar)
                else:  # si no (visor apagado o falló el historial)...
                    ui_images = self._prepare_preview(images)  # ...se guardan como antes
            except Exception as err:  # cualquier problema...
                wp_logger.error(f"No pude preparar la previsualización flotante: {err}", "WatchPoint")  # ...se anota

        return {"ui": {"images": ui_images}, "result": (images,)}

    def _copy_to_temp(self, entries):
        """Copia a la carpeta temporal de ComfyUI los PNG ya guardados en el historial."""
        output_dir = folder_paths.get_temp_directory()  # carpeta temporal de ComfyUI
        results = []  # lo que verá la ventana flotante
        for entry in entries:  # por cada imagen del historial...
            source = history.get_path(entry["id"])  # ...su archivo
            if not source:  # si ya se borró (límites)...
                continue  # ...se salta
            filename = f"watchpoint_{int(time.time() * 1000)}_{uuid.uuid4().hex[:6]}_{entry['idx']}.png"  # nombre único
            shutil.copyfile(source, os.path.join(output_dir, filename))  # copia directa del archivo
            results.append({"filename": filename, "subfolder": "", "type": "temp"})  # formato que entiende /view
        return results  # lista para la ventana flotante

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
