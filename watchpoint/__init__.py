"""Subpaquete Watch Point: reexporta el registro del nodo y la limpieza global (API V1)."""
# Trae el registro del nodo WatchPoint y su función de limpieza al cerrar.
# La implementación se dividió en módulos (Etapa 5): el registro vive en node.py.
from .node import (
    NODE_CLASS_MAPPINGS,
    NODE_DISPLAY_NAME_MAPPINGS,
    cleanup_all_watchpoints,
)

# Lo que la suite GmorksNodes puede importar de aquí
__all__ = ["NODE_CLASS_MAPPINGS", "NODE_DISPLAY_NAME_MAPPINGS", "cleanup_all_watchpoints"]
