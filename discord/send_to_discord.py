import os
import json
import numpy as np
from PIL import Image
from PIL.PngImagePlugin import PngInfo
import random
import folder_paths
import configparser

from ..core import logging as log  # log unificado de la suite (prefijo [GmorksNodes])
from ..core import paths as core_paths  # resolución de rutas de la suite
from .webhook import DiscordSender  # lógica de envío a Discord


class PreviewImageWithDiscord:
    """
    Nodo de ComfyUI que genera previsualizaciones y las envía a Discord.

    Delega la lógica de red y transporte en la clase DiscordSender.
    """

    def __init__(self):
        """
        Inicializa el nodo cargando la configuración y preparando el emisor.
        """
        self.output_dir = folder_paths.get_temp_directory()
        self.type = "temp"
        self.prefix_append = "_temp_" + ''.join(random.choice("abcdefghijklmnopqrstupvxyz") for x in range(5))
        self.compress_level = 1
        
        # Carga de configuración
        self.config = self.load_config()
        webhook_url = self.config.get('Discord', 'webhook_url', fallback='')
        
        # Inicializar el emisor de Discord con los ajustes del config.ini
        self.sender = DiscordSender(
            webhook_url=webhook_url,
            batch_size=self.config.getint('Discord', 'batch_size', fallback=5),
            enable_fallback=self.config.getboolean('Fallback', 'enable_fallback', fallback=True),
            enable_compression=self.config.getboolean('Fallback', 'enable_compression', fallback=True),
            compression_quality=self.config.getint('Fallback', 'compression_quality', fallback=80),
            max_file_size_mb=self.config.getfloat('Fallback', 'max_file_size_mb', fallback=8.0)
        )

    def load_config(self):
        """Carga la configuración desde el archivo config.ini local."""
        config = configparser.ConfigParser()
        config_path = core_paths.resource(__file__, 'config.ini')
        config.read(config_path)
        return config

    @classmethod
    def INPUT_TYPES(cls):
        """
        Define los tipos de entrada del nodo.

        Devuelve:
            dict: diccionario con las entradas obligatorias y ocultas.
        """
        return {
            "required": {
                "images": ("IMAGE",),
                "send_to_discord": ("BOOLEAN", {"default": False}),
                "batch_mode": ("BOOLEAN", {"default": False}),
            },
            "optional": {
                "passthrough_image": ("IMAGE",),
            },
            "hidden": {
                "prompt": "PROMPT",
                "extra_pnginfo": "EXTRA_PNGINFO",
            },
        }

    RETURN_TYPES = ("IMAGE",)
    RETURN_NAMES = ("image",)
    FUNCTION = "preview_images"
    OUTPUT_NODE = True
    CATEGORY = "Gmorks/Image"

    def preview_images(self, images, send_to_discord=False, batch_mode=False, passthrough_image=None, prompt=None, extra_pnginfo=None):
        """
        Previsualiza las imágenes y, opcionalmente, las envía a Discord.

        Argumentos:
            images (list): lista de imágenes a previsualizar.
            send_to_discord (bool): si se envían las imágenes a Discord.
            batch_mode (bool): si se envían las imágenes en modo lote.
            passthrough_image (list, opcional): imagen opcional para pasar de largo (passthrough).
            prompt (str, opcional): texto del prompt a añadir como metadato.
            extra_pnginfo (dict, opcional): información adicional a añadir como metadato.

        Devuelve:
            dict: diccionario con los resultados de la interfaz (detalles de las imágenes) y la salida de imagen opcional.
        """
        full_output_folder, filename, counter, subfolder, filename_prefix = folder_paths.get_save_image_path("ComfyUI", self.output_dir, images[0].shape[1], images[0].shape[0])
        results = list()
        for image in images:
            i = 255. * image.cpu().numpy()
            img = Image.fromarray(np.clip(i, 0, 255).astype(np.uint8))

            metadata = PngInfo()
            if prompt is not None:
                metadata.add_text("prompt", json.dumps(prompt))
            if extra_pnginfo is not None:
                for x in extra_pnginfo:
                    metadata.add_text(x, json.dumps(extra_pnginfo[x]))

            file = f"{filename}_{counter:05}_.png"
            full_path = os.path.join(full_output_folder, file)
            img.save(full_path, pnginfo=metadata, compress_level=self.compress_level)

            results.append({
                "filename": file,
                "subfolder": subfolder,
                "type": self.type
            })

            # Enviar la imagen a Discord si está activado
            if send_to_discord and self.sender.webhook_url:
                # Extraer el JSON del workflow si está disponible
                workflow_json = None
                if extra_pnginfo and 'workflow' in extra_pnginfo:
                    workflow_json = extra_pnginfo['workflow']

                if batch_mode:
                    # Guardar la ruta de la imagen y el JSON del workflow para el procesamiento por lote
                    self.sender.enqueue(full_path, file, workflow_json)
                else:
                    self.sender.send_single(full_path, file, workflow_json)

            counter += 1

        # Enviar las imágenes que hayan quedado pendientes en la cola
        if send_to_discord and batch_mode:
            self.sender.flush()

        # Registrar el JSON del workflow si está disponible (útil para depurar y para funciones futuras)
        if extra_pnginfo and 'workflow' in extra_pnginfo:
            log.debug(f"Workflow JSON detectado: {len(str(extra_pnginfo['workflow']))} caracteres")
            # Opcionalmente, registrar el workflow en un archivo para su análisis
            try:
                workflow_log_path = os.path.join(self.output_dir, "workflow_log.json")
                with open(workflow_log_path, 'w') as f:
                    json.dump(extra_pnginfo['workflow'], f, indent=2)
                log.debug(f"Workflow guardado en: {workflow_log_path}")
            except Exception as e:
                log.warning(f"No pude guardar el workflow: {e}")

        # Devolver la salida adecuada según se use o no el passthrough
        output_image = passthrough_image if passthrough_image is not None else images
        return {"ui": {"images": results}, "result": (output_image,)}


# Asignaciones de la clase del nodo
NODE_CLASS_MAPPINGS = {
    "PreviewImageWithDiscord": PreviewImageWithDiscord
}

# Nombres visibles del nodo
NODE_DISPLAY_NAME_MAPPINGS = {
    "PreviewImageWithDiscord": "📤 Preview Image (Discord)"  # nombre visible en el menú
}
