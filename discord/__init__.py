"""Subpaquete Send to Discord: reexporta el registro del nodo (API V1)."""
# Trae el registro del nodo definido en send_to_discord.py
from .send_to_discord import NODE_CLASS_MAPPINGS, NODE_DISPLAY_NAME_MAPPINGS

# Lo que la suite GmorksNodes puede importar de aquí
__all__ = ["NODE_CLASS_MAPPINGS", "NODE_DISPLAY_NAME_MAPPINGS"]
