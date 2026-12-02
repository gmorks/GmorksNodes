# El nodo "Character Library" (API V3 de ComfyUI).
import numpy as np  # para convertir la imagen en una matriz de números
import torch  # ComfyUI representa las imágenes como tensores de torch
from PIL import Image, ImageOps  # para abrir la imagen y respetar su orientación

from comfy_api.latest import io  # herramientas V3 para definir nodos

from . import character_logic as logic  # la lógica que arma el prompt
from . import library_store as store  # el almacenamiento de la biblioteca


def _load_reference_tensor(path):  # convierte la imagen de referencia en un IMAGE de ComfyUI
    if path is None:  # si no se eligió referencia...
        return torch.zeros((1, 64, 64, 3), dtype=torch.float32)  # ...se devuelve una imagen negra de 64x64 como relleno
    with Image.open(path) as img:  # se abre la imagen
        img = ImageOps.exif_transpose(img)  # se corrige la rotación si la foto la trae en los metadatos
        if img.mode == "I":  # imágenes de 16 bits
            img = img.point(lambda value: value * (1 / 255))  # se escalan a 8 bits (igual que el nodo Load Image)
        img = img.convert("RGB")  # se pasa a RGB (sin transparencia)
        array = np.array(img).astype(np.float32) / 255.0  # valores de 0 a 1, como espera ComfyUI
    return torch.from_numpy(array)[None, ...]  # se agrega la dimensión de lote: [1, alto, ancho, 3]


class CharacterLibraryNode(io.ComfyNode):  # la clase del nodo
    @classmethod  # V3 usa métodos de clase
    def define_schema(cls):  # define cómo se ve el nodo
        options = logic.gather_options()  # lee la biblioteca para llenar los dropdowns
        return io.Schema(  # el esquema del nodo
            node_id="GmorksCharacterLibrary",  # identificador único
            display_name="📚 Character Library",  # nombre que ves en el menú
            category="Gmorks/Characters",  # menú donde aparece (misma categoría "Gmorks" de tus otros nodos)
            description="Biblioteca de personajes: datos, outfits, accesorios y referencias desde una carpeta por personaje.",  # texto de ayuda
            inputs=[  # entradas del nodo
                io.Combo.Input("character", options=options["characters"], tooltip="Personaje a usar (se ignora si character_index es 0 o mayor)."),  # dropdown de personaje
                io.Combo.Input("outfit", options=options["outfits"], default=logic.DEFAULT_OUTFIT, tooltip="Outfit. '(default)' usa el default_outfit del personaje. Si el personaje no tiene el outfit elegido, el nodo falla con un mensaje claro."),  # dropdown de outfit
                io.Combo.Input("accessory", options=options["accessories"], default=logic.NO_ACCESSORY, tooltip="Accesorio situacional. Si el personaje no lo tiene, simplemente no se agrega."),  # dropdown de accesorio
                io.Combo.Input("reference", options=options["references"], default=logic.NO_REFERENCE, tooltip="Imagen de referencia de la carpeta refs/ del personaje."),  # dropdown de referencia
                io.Int.Input("character_index", default=-1, min=-1, max=9999, tooltip="-1 usa el dropdown. 0 o mayor elige el personaje por posición (para tu cycler; da la vuelta al llegar al final)."),  # índice opcional
                io.String.Input("face_extra", default="", multiline=True, optional=True, tooltip="Texto extra para el bloque de rostro. Aquí conectas tu Wildcard Expression."),  # extra de rostro
                io.String.Input("outfit_override", default="", multiline=True, optional=True, tooltip="Si llega texto, reemplaza al outfit elegido. Aquí va tu wildcard de outfit o el nude."),  # reemplazo de outfit
            ],  # fin de las entradas
            outputs=[  # salidas del nodo (el orden importa)
                io.String.Output("name", display_name="name"),  # nombre del personaje
                io.String.Output("trigger", display_name="trigger"),  # trigger word
                io.String.Output("face_block", display_name="face_block"),  # rostro + extra + expresión
                io.String.Output("hair_block", display_name="hair_block"),  # peinado + color
                io.String.Output("body", display_name="body"),  # tipo de cuerpo
                io.String.Output("outfit", display_name="outfit"),  # outfit completo
                io.String.Output("outfit_upper", display_name="outfit_upper"),  # solo la parte superior
                io.String.Output("outfit_lower", display_name="outfit_lower"),  # solo la parte inferior
                io.String.Output("accessories", display_name="accessories"),  # accesorios elegidos
                io.String.Output("character_prompt", display_name="character_prompt"),  # prompt completo
                io.String.Output("negative", display_name="negative"),  # negativo del personaje
                io.Image.Output("reference", display_name="reference"),  # imagen de referencia
                io.String.Output("reference_name", display_name="reference_name"),  # nombre de la referencia
            ],  # fin de las salidas
        )  # fin del esquema

    @classmethod  # método de clase
    def fingerprint_inputs(cls, **kwargs):  # le dice a ComfyUI si algo cambió en disco (para no usar resultados viejos)
        try:  # nunca debe romper la ejecución
            return store.library_fingerprint()  # huella de todos los JSON y referencias de la biblioteca
        except Exception as err:  # si algo falla...
            return f"error:{err}"  # ...se devuelve un valor que no rompe; execute dará el mensaje claro

    @classmethod  # método de clase
    def execute(cls, character, outfit, accessory, reference, character_index=-1, face_extra=None, outfit_override=None):  # lo que hace el nodo al correr
        result = logic.build_character(  # se arman todas las salidas (puede lanzar un error claro)
            character=character,  # personaje del dropdown
            outfit=outfit,  # outfit elegido
            accessory=accessory,  # accesorio elegido
            reference=reference,  # referencia elegida
            character_index=character_index,  # índice opcional
            face_extra=face_extra or "",  # extra de rostro (vacío si no se conectó nada)
            outfit_override=outfit_override or "",  # override de outfit (vacío si no se conectó nada)
        )  # fin de la llamada
        image = _load_reference_tensor(result["reference_path"])  # se carga la imagen de referencia (o el relleno negro)
        return io.NodeOutput(  # se devuelven las salidas en el mismo orden del esquema
            result["name"],  # name
            result["trigger"],  # trigger
            result["face_block"],  # face_block
            result["hair_block"],  # hair_block
            result["body"],  # body
            result["outfit"],  # outfit
            result["outfit_upper"],  # outfit_upper
            result["outfit_lower"],  # outfit_lower
            result["accessories"],  # accessories
            result["character_prompt"],  # character_prompt
            result["negative"],  # negative
            image,  # reference
            result["reference_name"],  # reference_name
        )  # fin de las salidas


def _load_optional_tensor(path):  # igual que _load_reference_tensor, pero si no hay imagen devuelve None (vacío) en vez de una imagen negra
    if path is None:  # si falta la imagen...
        return None  # ...la salida va vacía (los nodos con entrada opcional la ignoran)
    return _load_reference_tensor(path)  # si existe, se carga normalmente


class CharacterRefsNode(io.ComfyNode):  # nodo companion: saca face, body y uniform del personaje
    @classmethod  # V3 usa métodos de clase
    def define_schema(cls):  # define cómo se ve el nodo
        options = logic.gather_options()  # lee la biblioteca para llenar el dropdown de personajes
        return io.Schema(  # el esquema del nodo
            node_id="GmorksCharacterRefs",  # identificador único
            display_name="🖼️ Character Refs",  # nombre que ves en el menú
            category="Gmorks/Characters",  # el mismo menú que Character Library
            description="Saca las referencias face, body y uniform del personaje (de su carpeta refs/). Si falta una, esa salida va vacía.",  # texto de ayuda
            inputs=[  # entradas del nodo
                io.Combo.Input("character", options=options["characters"], tooltip="Personaje a usar (se ignora si hay name conectado o character_index es 0 o mayor)."),  # dropdown de personaje
                io.Int.Input("character_index", default=-1, min=-1, max=9999, tooltip="-1 usa el dropdown. 0 o mayor elige el personaje por posición (para tu cycler; da la vuelta al llegar al final)."),  # índice opcional
                io.String.Input("name", default="", optional=True, tooltip="Conecta aquí la salida name de Character Library: así los dos nodos siempre apuntan al mismo personaje. Si trae texto, manda sobre el índice y el dropdown."),  # nombre conectado
            ],  # fin de las entradas
            outputs=[  # salidas del nodo (el orden importa)
                io.Image.Output("face", display_name="face"),  # referencia del rostro
                io.Image.Output("body", display_name="body"),  # referencia del cuerpo
                io.Image.Output("uniform", display_name="uniform"),  # referencia del uniforme
            ],  # fin de las salidas
        )  # fin del esquema

    @classmethod  # método de clase
    def fingerprint_inputs(cls, **kwargs):  # le dice a ComfyUI si algo cambió en disco (para no usar resultados viejos)
        try:  # nunca debe romper la ejecución
            return store.library_fingerprint()  # huella de todos los JSON y referencias de la biblioteca
        except Exception as err:  # si algo falla...
            return f"error:{err}"  # ...se devuelve un valor que no rompe; execute dará el mensaje claro

    @classmethod  # método de clase
    def execute(cls, character, character_index=-1, name=None):  # lo que hace el nodo al correr
        result = logic.build_refs(name=name or "", character=character, character_index=character_index)  # se resuelve el personaje y se buscan las tres imágenes
        return io.NodeOutput(*(_load_optional_tensor(result[stem]) for stem in logic.REQUIRED_REFS))  # face, body y uniform (None si falta alguna)
