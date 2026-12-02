"""Subpaquete Character LoRA: reexporta el registro del nodo CharacterLoraSlot (API V1)."""

# Trae el registro de nodos definido en el archivo principal del subpaquete
from .character_lora_loader import NODE_CLASS_MAPPINGS, NODE_DISPLAY_NAME_MAPPINGS

# Lo que la suite GmorksNodes puede importar de aquí
__all__ = ["NODE_CLASS_MAPPINGS", "NODE_DISPLAY_NAME_MAPPINGS"]
