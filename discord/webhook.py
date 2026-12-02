"""Lógica de envío de imágenes a Discord por webhook (transporte puro, sin ComfyUI).

Extraído de `send_to_discord.py` (Etapa 5 del plan de refactor) sin cambios de
comportamiento. Agrupa:

  - la acumulación por lotes,
  - la compresión automática a WebP cuando hace falta,
  - el respaldo mediante envíos individuales si falla el lote,
  - la limpieza de los archivos temporales generados.

La clase no depende de ComfyUI: recibe su configuración por constructor.
"""
import os
import json
from PIL import Image
import requests

from ..core import logging as log  # log unificado de la suite (prefijo [GmorksNodes])


class DiscordSender:
    """
    Envía imágenes (y el JSON del workflow) a un webhook de Discord.

    Se encarga de acumular lotes, comprimir si hace falta, aplicar respaldo
    mediante envíos individuales y borrar los temporales generados.
    """

    def __init__(self, webhook_url, batch_size=5, enable_fallback=True,
                 enable_compression=True, compression_quality=80, max_file_size_mb=8.0):
        """
        Inicializa el emisor con la URL del webhook y la política de envío.

        Argumentos:
            webhook_url (str): URL del webhook de Discord.
            batch_size (int): número de imágenes a acumular antes de enviar un lote.
            enable_fallback (bool): enviar de a una si falla el envío por lote.
            enable_compression (bool): comprimir a WebP si supera el tamaño máximo.
            compression_quality (int): calidad de la compresión WebP.
            max_file_size_mb (float): tamaño máximo por archivo antes de comprimir.
        """
        self.webhook_url = webhook_url
        self.batch_size = batch_size
        self.enable_fallback = enable_fallback
        self.enable_compression = enable_compression
        self.compression_quality = compression_quality
        self.max_file_size_mb = max_file_size_mb

        self.image_queue = []
        self.last_status = "Listo"  # estado del último envío

    def get_file_size_mb(self, file_path):
        """
        Obtiene el tamaño de un archivo en megabytes.

        Argumentos:
            file_path (str): ruta del archivo.

        Devuelve:
            float: tamaño del archivo en MB.
        """
        return os.path.getsize(file_path) / (1024 * 1024)

    def compress_image(self, image_path):
        """
        Comprime una imagen a formato WebP para reducir su tamaño.

        Argumentos:
            image_path (str): ruta de la imagen original.

        Devuelve:
            str: ruta del archivo comprimido.

        Lanza:
            Exception: si ocurre un error durante la compresión.
        """
        log.warning("Aviso: comprimir a WebP eliminará los metadatos del workflow del PNG")

        try:
            with Image.open(image_path) as img:
                # Convertir al modo adecuado para WebP
                if img.mode in ('RGBA', 'LA', 'P'):
                    if img.mode == 'P' and 'transparency' in img.info:
                        img = img.convert('RGBA')
                    elif img.mode == 'LA':
                        img = img.convert('RGBA')
                else:
                    img = img.convert('RGB')

                # Generar el nombre del archivo comprimido
                base_name = os.path.splitext(os.path.basename(image_path))[0]
                compressed_path = os.path.join(os.path.dirname(image_path), f"{base_name}_compressed.webp")

                # Guardar con compresión WebP
                img.save(compressed_path, 'WEBP', quality=self.compression_quality, optimize=True)

                return compressed_path

        except Exception as e:
            raise Exception(f"Error al comprimir la imagen: {e}")

    def _get_mime_type(self, file_path):
        """
        Determina el tipo MIME según la extensión del archivo.

        Argumentos:
            file_path (str): ruta del archivo.

        Devuelve:
            str: cadena con el tipo MIME.
        """
        ext = file_path.lower()
        if ext.endswith('.webp'):
            return 'image/webp'
        elif ext.endswith(('.jpg', '.jpeg')):
            return 'image/jpeg'
        else:
            return 'image/png'

    def _cleanup_temp_files(self, current_path, original_path, workflow_path):
        """
        Borra los archivos temporales creados durante el procesamiento.

        Argumentos:
            current_path (str): ruta de la imagen actual (posiblemente comprimida).
            original_path (str): ruta de la imagen original.
            workflow_path (str): ruta del archivo JSON del workflow.
        """
        for path in [current_path, workflow_path]:
            if path and path != original_path and os.path.exists(path):
                try:
                    os.remove(path)
                except OSError:
                    pass

    def enqueue(self, image_path, filename, workflow_json=None):
        """
        Encola una imagen para su envío por lote; envía cuando el lote se llena.

        Argumentos:
            image_path (str): ruta del archivo de imagen.
            filename (str): nombre del archivo de imagen.
            workflow_json (dict, opcional): JSON del workflow a enviar con la imagen.
        """
        self.image_queue.append((image_path, filename, workflow_json))
        if len(self.image_queue) >= self.batch_size:
            self.send_batch()

    def flush(self):
        """Envía las imágenes que hayan quedado pendientes en la cola."""
        if self.image_queue:
            self.send_batch()

    def send_single(self, image_path, filename, workflow_json=None):
        """
        Envía una sola imagen a Discord con respaldo inteligente y compresión.

        Argumentos:
            image_path (str): ruta del archivo de imagen.
            filename (str): nombre del archivo de imagen.
            workflow_json (dict, opcional): JSON del workflow a enviar junto con las imágenes comprimidas.
        """
        self.last_status = "📤 Enviando..."
        current_path = image_path
        attempts = []
        workflow_path = None

        # Comprobar si hace falta comprimir
        if self.enable_compression and self.get_file_size_mb(current_path) > self.max_file_size_mb:
            try:
                current_path = self.compress_image(current_path)
                attempts.append(f"Comprimido a {self.get_file_size_mb(current_path):.1f}MB")

                # Crear el archivo JSON del workflow si está disponible
                if workflow_json:
                    base_name = os.path.splitext(filename)[0]
                    workflow_filename = f"{base_name}_workflow.json"
                    workflow_path = os.path.join(os.path.dirname(current_path), workflow_filename)

                    try:
                        with open(workflow_path, 'w') as f:
                            json.dump(workflow_json, f, indent=2)
                        attempts.append("+ workflow JSON")
                        log.debug("El workflow JSON se enviará junto con la imagen comprimida")
                    except Exception as e:
                        log.warning(f"No pude crear el archivo de workflow: {e}")
                        workflow_path = None

            except Exception as e:
                log.error(f"Error al comprimir la imagen: {e}")

        # Intentar el envío
        success = self._attempt_send_single(current_path, filename, workflow_path)

        if success:
            self.last_status = "✅ Enviado"
            if attempts:
                log.info(f"Imagen enviada correctamente: {filename} ({', '.join(attempts)})")
            else:
                log.info(f"Imagen enviada correctamente: {filename}")
        else:
            self.last_status = "❌ Error"
            log.error(f"Error al enviar la imagen: {filename}")

        # Borrar los archivos temporales
        self._cleanup_temp_files(current_path, image_path, workflow_path)

    def _attempt_send_single(self, image_path, filename, workflow_path=None):
        """
        Intenta enviar una sola imagen a Discord, opcionalmente con el archivo JSON del workflow.

        Argumentos:
            image_path (str): ruta del archivo de imagen.
            filename (str): nombre del archivo.
            workflow_path (str, opcional): ruta del archivo JSON del workflow.

        Devuelve:
            bool: True si el envío fue correcto, False en caso contrario.
        """
        try:
            # Determinar el tipo MIME
            mime_type = self._get_mime_type(image_path)

            files = {}

            # Añadir el archivo de imagen
            with open(image_path, 'rb') as img_file:
                files['file'] = (filename, img_file.read(), mime_type)

            # Añadir el archivo JSON del workflow si está disponible
            if workflow_path and os.path.exists(workflow_path):
                with open(workflow_path, 'rb') as workflow_file:
                    files['file1'] = (os.path.basename(workflow_path), workflow_file.read(), 'application/json')

            response = requests.post(self.webhook_url, files=files, timeout=30)
            return response.status_code == 200

        except Exception as e:
            log.error(f"Error en el envío individual: {e}")
            return False

    def send_batch(self):
        """
        Envía un lote de imágenes a Discord con respaldo inteligente.
        """
        if not self.image_queue:
            return

        self.last_status = f"📤 Enviando lote ({len(self.image_queue)} imágenes)..."

        # Intentar primero el envío por lote
        batch_success = self._attempt_send_batch()

        if batch_success:
            self.last_status = f"✅ Lote enviado ({len(self.image_queue)} imágenes)"
            log.info(f"Lote de {len(self.image_queue)} imágenes enviado correctamente")
        elif self.enable_fallback:
            # Respaldo: enviar de a una
            self.last_status = "🔄 Respaldo: enviando de a una..."
            log.info("Respaldo activado: se enviarán las imágenes de a una")

            success_count = 0
            for image_data in self.image_queue:
                image_path, filename, workflow_json = image_data
                if self._attempt_send_single_for_batch(image_path, filename, workflow_json):
                    success_count += 1

            if success_count == len(self.image_queue):
                self.last_status = f"✅ Enviadas de a una ({success_count}/{len(self.image_queue)})"
            else:
                self.last_status = f"⚠️ Parcial ({success_count}/{len(self.image_queue)})"

            log.info(f"Respaldo completado: {success_count}/{len(self.image_queue)} imágenes enviadas")
        else:
            self.last_status = "❌ Error de lote"
            log.error("Error al enviar el lote y respaldo desactivado")

        self.image_queue.clear()

    def _attempt_send_batch(self):
        """
        Intenta enviar un lote de imágenes a Discord.

        Devuelve:
            bool: True si el envío fue correcto, False en caso contrario.
        """
        try:
            files = {}
            total_size = 0

            for i, image_data in enumerate(self.image_queue):
                image_path, filename, workflow_json = image_data
                file_size = self.get_file_size_mb(image_path)
                total_size += file_size

                # Comprobar el límite de Discord (25MB en total)
                if total_size > 25:
                    log.warning(f"El lote supera los 25MB ({total_size:.1f}MB), activando respaldo")
                    return False

                with open(image_path, 'rb') as img_file:
                    # Determinar el tipo MIME
                    mime_type = self._get_mime_type(image_path)
                    files[f'file{i}'] = (filename, img_file.read(), mime_type)

            response = requests.post(self.webhook_url, files=files, timeout=60)
            return response.status_code == 200

        except Exception as e:
            log.error(f"Error en el envío por lote: {e}")
            return False

    def _attempt_send_single_for_batch(self, image_path, filename, workflow_json=None):
        """
        Intenta enviar una imagen individual como parte del respaldo del lote.

        Argumentos:
            image_path (str): ruta del archivo de imagen.
            filename (str): nombre del archivo.
            workflow_json (dict, opcional): JSON del workflow a enviar junto con las imágenes comprimidas.

        Devuelve:
            bool: True si el envío fue correcto, False en caso contrario.
        """
        current_path = image_path
        workflow_path = None

        # Aplicar compresión si está activada y hace falta
        if self.enable_compression and self.get_file_size_mb(current_path) > self.max_file_size_mb:
            try:
                current_path = self.compress_image(current_path)

                # Si se comprimió y hay JSON del workflow, crear un archivo JSON temporal
                if workflow_json:
                    base_name = os.path.splitext(filename)[0]
                    workflow_filename = f"{base_name}_workflow.json"
                    workflow_path = os.path.join(os.path.dirname(current_path), workflow_filename)

                    try:
                        with open(workflow_path, 'w') as f:
                            json.dump(workflow_json, f, indent=2)
                    except Exception as e:
                        log.warning(f"No pude crear el archivo de workflow para el respaldo del lote: {e}")
                        workflow_path = None

            except Exception as e:
                log.error(f"Error al comprimir {filename}: {e}")

        # Intentar el envío
        success = self._attempt_send_single(current_path, filename, workflow_path)

        # Borrar los archivos temporales
        self._cleanup_temp_files(current_path, image_path, workflow_path)

        return success
