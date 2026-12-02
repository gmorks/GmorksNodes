"""GmorksNodes: suite unificada de nodos y widgets para ComfyUI.

Reúne en un solo paquete:
  - Character LoRA (nodo V1 por personaje con hasta 3 LoRAs).
  - Character Library y Character Refs (nodos V3 + editor web).
  - WP Smart List Cycler (nodo V1 con ciclado de listas).
  - Watch Point (nodo V1 con previsualización flotante y visor web en /gmorks/watchpoint/).
  - Preview Image (Discord) (nodo V1 que previsualiza y envía a Discord).
  - Prompt Cleaner (extensión JS, sin nodos).

Punto de entrada que ComfyUI importa al cargar el paquete. Aquí se juntan:
el registro de nodos (V1 y V3), la carpeta web y las rutas del editor.

Nota: ComfyUI, al cargar un paquete, usa `NODE_CLASS_MAPPINGS` si existe y solo
mira `comfy_entrypoint` en caso contrario (es un `if/elif`). Por eso los nodos
V3 de Character Library, que antes se registraban por extensión, ahora se suman
directamente al diccionario unificado. Así todos los nodos cargan con una sola vía.
"""

from .core import logging as log  # log unificado de la suite (prefijo [GmorksNodes])

# ---------------------------------------------------------------------------
# Rutas web del editor de personajes
# (se registran al importar el paquete, antes de que arranque el servidor)
# ---------------------------------------------------------------------------
try:  # dentro de ComfyUI, PromptServer existe; fuera (pruebas) no
    from server import PromptServer  # servidor de ComfyUI
    from .character_library import editor_routes  # rutas del editor de personajes

    editor_routes.register(PromptServer.instance.routes)  # se agregan a las rutas de ComfyUI
except Exception as err:  # si algo falla, el resto de la suite sigue funcionando
    log.warning(f"No pude registrar las rutas del editor de personajes: {err}")  # aviso en consola

# ---------------------------------------------------------------------------
# Rutas web del visor de Watch Point (Etapa W1): página, estado y WebSocket
# (bloque aparte: si falla, el editor de personajes y el resto no se afectan)
# ---------------------------------------------------------------------------
try:  # dentro de ComfyUI, PromptServer existe; fuera (pruebas) no
    from server import PromptServer as _WPPromptServer  # servidor de ComfyUI
    from .watchpoint import web_bridge as _wp_web_bridge  # puente web de Watch Point

    _wp_web_bridge.register(_WPPromptServer.instance.routes)  # se agregan a las rutas de ComfyUI
except Exception as err:  # si algo falla, el resto de la suite sigue funcionando
    log.warning(f"No pude registrar las rutas del visor de Watch Point: {err}")  # aviso en consola

# ---------------------------------------------------------------------------
# Nodos V1 (registrados por diccionario) de cada subpaquete
# ---------------------------------------------------------------------------
from .character_lora import NODE_CLASS_MAPPINGS as LORA_CLASS, NODE_DISPLAY_NAME_MAPPINGS as LORA_DISPLAY
from .wp_list import NODE_CLASS_MAPPINGS as WP_CLASS, NODE_DISPLAY_NAME_MAPPINGS as WP_DISPLAY
from .watchpoint import (
    NODE_CLASS_MAPPINGS as WATCH_CLASS,
    NODE_DISPLAY_NAME_MAPPINGS as WATCH_DISPLAY,
    cleanup_all_watchpoints,
)
from .discord import NODE_CLASS_MAPPINGS as DISCORD_CLASS, NODE_DISPLAY_NAME_MAPPINGS as DISCORD_DISPLAY

# ---------------------------------------------------------------------------
# Nodos V3 (io.ComfyNode) de Character Library
# ---------------------------------------------------------------------------
from .character_library.nodes import CharacterLibraryNode, CharacterRefsNode
from .character_library import library_store as store

# Diccionarios unificados que ComfyUI lee al cargar el paquete.
# En los nodos V3 la clave debe ser igual al node_id del esquema.
NODE_CLASS_MAPPINGS = {
    **LORA_CLASS,  # 🎭 Character LoRA
    **WP_CLASS,  # 🔄 Smart List Cycler (WP)
    **WATCH_CLASS,  # 👁️ Watch Point
    **DISCORD_CLASS,  # 📤 Preview Image (Discord)
    "GmorksCharacterLibrary": CharacterLibraryNode,  # 📚 Character Library (V3)
    "GmorksCharacterRefs": CharacterRefsNode,  # 🖼️ Character Refs (V3)
}
NODE_DISPLAY_NAME_MAPPINGS = {
    **LORA_DISPLAY,  # nombres visibles V1
    **WP_DISPLAY,
    **WATCH_DISPLAY,
    **DISCORD_DISPLAY,
    "GmorksCharacterLibrary": "📚 Character Library",  # nombres visibles V3
    "GmorksCharacterRefs": "🖼️ Character Refs",
}

# Carpeta con todo el JavaScript de la suite (ComfyUI la sirve automáticamente)
WEB_DIRECTORY = "./web"

# Aviso en consola con la ubicación de la biblioteca de personajes y cuántos hay
try:
    _count = len(store.list_characters())  # cuántos personajes hay en la biblioteca
    log.info(f"Character Library: {store.library_root()} ({_count} personajes)")  # aviso en consola
except Exception as err:  # si la biblioteca aún no existe, no rompe la carga
    log.warning(f"No pude leer la biblioteca de personajes: {err}")  # aviso en consola

# Lo que ComfyUI puede leer de este paquete
__all__ = ["NODE_CLASS_MAPPINGS", "NODE_DISPLAY_NAME_MAPPINGS", "WEB_DIRECTORY", "cleanup_all_watchpoints"]
