"""Utilidades compartidas por toda la suite GmorksNodes.

Estos módulos no dependen de ComfyUI ni de ningún subpaquete: solo de la
librería estándar de Python. Así se pueden importar desde cualquier parte de
la suite (y también fuera de ComfyUI, por ejemplo en los scripts sueltos).

Módulos:
- `logging`:  registro unificado con el prefijo [GmorksNodes].
- `paths`:    resolución de rutas relativas a los archivos del paquete.
- `atomic_io`: escritura atómica y lectura tolerante de JSON.
"""

# Lo que la suite GmorksNodes puede importar de aquí
__all__ = ["logging", "paths", "atomic_io"]
