"""Nodo CharacterLoraSlot para ComfyUI (BETA).

Un nodo chico por personaje. Cada nodo tiene:
  - el nombre de UN personaje,
  - hasta 3 LoRAs (cada uno con su strength_model).

Cómo funciona:
  - Recibe 'name' (el personaje que toca generar). Si coincide con el
    personaje de este nodo, aplica sus LoRAs a model y clip.
  - Si NO coincide, deja pasar model, clip y lora_stack sin tocarlos.
  - Se encadenan: el nodo del personaje 1 -> el del 2 -> ... -> el del 5.
    Solo el que coincida hace algo; los demás son "transparentes".
  - lora_stack sale como lista de (lora_name, strength_model, strength_clip),
    el formato de CR Apply LoRA Stack y Lora Stacker (LoraManager).
    Si no hay ningún LoRA activo, sale None (a propósito, evita errores
    en nodos downstream con entradas opcionales).
"""

import os  # para leer la fecha de modificación de los archivos de LoRA
from collections import OrderedDict  # diccionario ordenado para armar el caché
from typing import List, Optional, Tuple  # tipos para documentar mejor el código

import folder_paths  # utilidad de ComfyUI para encontrar las carpetas de modelos
import comfy.sd  # funciones de ComfyUI para aplicar LoRAs a model/clip
import comfy.utils  # funciones de ComfyUI para leer archivos .safetensors

from ..core import logging as log  # log unificado de la suite (prefijo [GmorksNodes])


# ----------------------------------------------------------------------------
# CONFIGURACIÓN (lo único que quizá quieras tocar)
# ----------------------------------------------------------------------------

LORAS_PER_NODE = 3  # cuántos LoRAs tiene cada nodo (si lo cambias, cambian los widgets del nodo)
CLIP_STRENGTH = 1.0  # fuerza fija sobre CLIP (ya no hay widget; antes siempre usabas 1.0)
MAX_CACHED_LORAS = 6  # cuántos LoRAs se guardan en RAM (cada uno pesa ~100-200 MB; baja esto si te falta RAM)
STRICT_MODE = True  # True = si un LoRA configurado falla, se detiene la generación; False = solo avisa y sigue

_LORA_CACHE = OrderedDict()  # caché global (lo comparten los 5 nodos): guarda LoRAs ya leídos del disco


# ----------------------------------------------------------------------------
# FUNCIONES AUXILIARES
# ----------------------------------------------------------------------------

def _fail(message: str) -> None:
    """Avisa fuerte de un problema y, en STRICT_MODE, detiene la ejecución."""
    banner = "!" * 70  # línea de signos de exclamación para que se note en la consola
    log.error(f"\n{banner}")  # imprime la línea de arriba
    log.error(f"[CharacterLoraSlot] {message}")  # imprime el mensaje del problema
    if STRICT_MODE:  # si el modo estricto está activo...
        log.error("[CharacterLoraSlot] Se detiene la ejecución (STRICT_MODE = True).")  # avisa que va a parar
        log.error(f"{banner}\n")  # cierra el recuadro de la consola
        raise RuntimeError(f"[CharacterLoraSlot] {message}")  # detiene la ejecución con el error
    log.warning("[CharacterLoraSlot] ATENCIÓN: la imagen se generará SIN este LoRA.")  # avisa de la consecuencia
    log.warning(f"{banner}\n")  # cierra el recuadro de la consola


def _read_lora_file(lora_path: str):
    """Lee un LoRA del disco, o lo toma del caché si ya se leyó antes."""
    key = (lora_path, os.path.getmtime(lora_path))  # clave = ruta + fecha de modificación (si reentrenas el LoRA, se relee)
    if key in _LORA_CACHE:  # si ya está en el caché...
        _LORA_CACHE.move_to_end(key)  # lo marca como "usado recientemente"
        return _LORA_CACHE[key]  # lo devuelve sin tocar el disco
    lora = comfy.utils.load_torch_file(lora_path, safe_load=True)  # si no, lo lee del disco
    _LORA_CACHE[key] = lora  # lo guarda en el caché
    while len(_LORA_CACHE) > MAX_CACHED_LORAS:  # si el caché se pasó del límite...
        _LORA_CACHE.popitem(last=False)  # saca el LoRA que lleva más tiempo sin usarse
    return lora  # devuelve el LoRA leído


def _apply_lora(model, clip, lora_name: str, strength_model: float) -> Tuple[object, object]:
    """Aplica un LoRA al par (model, clip). Si falla, avisa fuerte (ver _fail)."""
    lora_path = folder_paths.get_full_path("loras", lora_name)  # busca la ruta completa del archivo
    if not lora_path:  # si ComfyUI no encontró el archivo...
        _fail(f"No se encontró el LoRA '{lora_name}' en la carpeta de loras.")  # avisa (y quizá detiene)
        return model, clip  # (solo llega aquí si STRICT_MODE = False) sigue sin el LoRA
    try:  # intenta cargar y aplicar el LoRA
        log.debug(f"[CharacterLoraSlot] Cargando LoRA: {lora_name} (model={strength_model})")  # informa qué se carga
        lora = _read_lora_file(lora_path)  # lo lee del disco o del caché
        return comfy.sd.load_lora_for_models(  # lo aplica al modelo y al CLIP y devuelve el par nuevo
            model, clip, lora, strength_model, CLIP_STRENGTH
        )
    except Exception as e:  # si algo salió mal al cargar o aplicar...
        _fail(f"Falló al aplicar el LoRA '{lora_name}': {e}")  # avisa (y quizá detiene)
        return model, clip  # (solo llega aquí si STRICT_MODE = False) sigue sin el LoRA


# ----------------------------------------------------------------------------
# EL NODO
# ----------------------------------------------------------------------------

class CharacterLoraSlot:
    """Un personaje con hasta 3 LoRAs. Se encadena con los de los otros personajes."""

    def __init__(self):
        """Inicializa el nodo (no necesita guardar nada)."""
        pass  # no hay nada que inicializar

    @classmethod
    def INPUT_TYPES(cls):
        """Define las entradas del nodo."""
        lora_options = ["None"] + folder_paths.get_filename_list("loras")  # LoRAs disponibles + opción "None"
        required = {  # entradas obligatorias (incluye los widgets)
            "model": ("MODEL", {"tooltip": "Modelo (del checkpoint o del nodo anterior de la cadena)"}),  # modelo
            "clip": ("CLIP", {"tooltip": "CLIP (del checkpoint o del nodo anterior de la cadena)"}),  # CLIP
            "character": ("STRING", {  # cuadro de texto con el nombre del personaje de este nodo
                "default": "",  # vacío por defecto
                "tooltip": "Personaje de este nodo (se compara con 'name', sin importar mayúsculas)",  # ayuda
            }),
        }
        for slot in range(1, LORAS_PER_NODE + 1):  # recorre los 3 slots de LoRA
            required[f"lora_{slot}"] = (lora_options, {  # menú desplegable de LoRAs
                "default": "None",  # por defecto no hay LoRA
                "tooltip": f"LoRA {slot} de este personaje",  # texto de ayuda
            })
            required[f"strength_{slot}"] = ("FLOAT", {  # fuerza del LoRA sobre el modelo
                "default": 1.0, "min": -20.0, "max": 20.0, "step": 0.01,  # mismos rangos que antes
                "tooltip": f"Strength del LoRA {slot}",  # texto de ayuda
            })
        optional = {  # entradas opcionales (conectores)
            "name": ("STRING", {  # personaje que toca generar
                "forceInput": True,  # obliga a que sea un conector y no un cuadro de texto
                "tooltip": "Nombre del personaje a generar",  # texto de ayuda
            }),
            "lora_stack": ("LORA_STACK", {  # stack del nodo anterior de la cadena
                "tooltip": "Stack del nodo anterior (déjalo vacío en el primero de la cadena)",  # texto de ayuda
            }),
        }
        return {"required": required, "optional": optional}  # devuelve todo junto a ComfyUI

    RETURN_TYPES = ("MODEL", "CLIP", "LORA_STACK")  # tipos de las 3 salidas
    RETURN_NAMES = ("model", "clip", "lora_stack")  # nombres de las 3 salidas
    FUNCTION = "apply_character_loras"  # método que ComfyUI ejecuta
    CATEGORY = "Gmorks/Characters"  # carpeta del menú donde aparece el nodo (dentro de la suite GmorksNodes)
    DESCRIPTION = (  # texto de descripción del nodo
        "Un personaje con hasta 3 LoRAs. Si 'name' coincide con 'character', aplica sus LoRAs; "
        "si no, deja pasar model, clip y lora_stack sin cambios. Se encadenan entre sí."
    )

    def _build_entries(self, kwargs: dict) -> List[Tuple[str, float, float]]:
        """Arma las tuplas (lora_name, strength_model, strength_clip) de los LoRAs activos de este nodo."""
        entries = []  # lista vacía donde se van agregando los LoRAs
        for slot in range(1, LORAS_PER_NODE + 1):  # recorre los 3 slots
            lora_name = kwargs.get(f"lora_{slot}", "None")  # nombre del LoRA de ese slot
            strength = kwargs.get(f"strength_{slot}", 1.0)  # fuerza de ese LoRA
            if lora_name and lora_name != "None":  # si el slot tiene un LoRA real...
                entries.append((lora_name, strength, CLIP_STRENGTH))  # lo agrega con CLIP fijo
        return entries  # devuelve la lista armada

    def apply_character_loras(self, model, clip, character, name: Optional[str] = None,
                              lora_stack=None, **kwargs):
        """Aplica los LoRAs si 'name' coincide con 'character'; si no, deja todo pasar.

        Returns:
            (model, clip, lora_stack):
              - Sin coincidencia: exactamente lo que entró (incluido el stack entrante).
              - Con coincidencia: model y clip con los LoRAs aplicados, y lora_stack =
                stack entrante + los LoRAs de este nodo (None si queda vacío).
        """
        my_name = (character or "").strip().lower()  # nombre de este personaje, sin espacios y en minúsculas
        incoming = (name or "").strip().lower() if isinstance(name, str) else ""  # nombre que llegó, igual de limpio
        if not my_name or not incoming or my_name != incoming:  # si no hay coincidencia (o falta algún nombre)...
            return (model, clip, lora_stack)  # deja pasar todo sin tocar nada (sin imprimir, para no llenar la consola)

        log.debug(f"[CharacterLoraSlot] Coincidencia: '{character.strip()}'")  # informa que este nodo sí actúa
        entries = self._build_entries(kwargs)  # arma los LoRAs activos de este personaje
        if not entries:  # si el personaje coincide pero no tiene LoRAs configurados...
            log.warning(f"[CharacterLoraSlot] '{character.strip()}' no tiene LoRAs configurados.")  # avisa
        log.debug(f"[CharacterLoraSlot] LoRAs: {[entry[0] for entry in entries]}")  # informa cuáles se van a aplicar

        current_model, current_clip = model, clip  # empieza con el modelo y CLIP que entraron
        for lora_name, strength_model, _ in entries:  # recorre los LoRAs de este personaje
            current_model, current_clip = _apply_lora(  # aplica uno por uno, acumulando
                current_model, current_clip, lora_name, strength_model
            )

        combined = list(lora_stack or []) + entries  # junta el stack que entró con los LoRAs de este nodo
        return (current_model, current_clip, combined or None)  # devuelve todo (None si el stack quedó vacío)


# Registro del nodo en ComfyUI (clave nueva: no choca con el TripleLoraLoader viejo)
NODE_CLASS_MAPPINGS = {
    "CharacterLoraSlot": CharacterLoraSlot  # clave interna -> clase del nodo
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "CharacterLoraSlot": "🎭 Character LoRA (3 slots)"  # nombre que se ve en el menú
}
