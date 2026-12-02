"""Subpaquete WP Smart List Cycler: registro del nodo (API V1) y su ruta HTTP."""
# Importa la clase del nodo definida en list_cycler.py (registra además la ruta /wp/list_cycler/reset)
from .list_cycler import WPSmartListCycler

# Registro de nodos que ComfyUI leerá
NODE_CLASS_MAPPINGS = {"WPSmartListCycler": WPSmartListCycler}
NODE_DISPLAY_NAME_MAPPINGS = {"WPSmartListCycler": "🔄 Smart List Cycler (WP)"}

# Lo que la suite GmorksNodes puede importar de aquí
__all__ = ["NODE_CLASS_MAPPINGS", "NODE_DISPLAY_NAME_MAPPINGS"]
