"""Resolución de rutas de la suite GmorksNodes.

Centraliza el cálculo de rutas relativas a los archivos del paquete en lugar de
repetir `os.path.dirname(__file__)` por todos lados, y expone la carpeta de
datos persistentes de la suite. Resolver por `__file__` evita rutas rotas si
algún día se mueve un archivo de sitio.

Solo usa la librería estándar.
"""
from pathlib import Path  # manera cómoda de trabajar con rutas


def package_root() -> Path:
    """Carpeta raíz del paquete GmorksNodes (la que contiene __init__.py)."""
    return Path(__file__).resolve().parents[1]  # este archivo vive en GmorksNodes/core/paths.py


def module_dir(module_file: str) -> Path:
    """Carpeta del módulo indicado; se le pasa normalmente su propio __file__."""
    return Path(module_file).resolve().parent  # carpeta que contiene ese archivo


def data_dir() -> Path:
    """Carpeta de datos persistentes de la suite (GmorksNodes/data). No la crea."""
    return package_root() / "data"  # datos que viajan con el paquete


def resource(module_file: str, *parts: str) -> Path:
    """Ruta a un recurso que vive junto al módulo indicado (por ejemplo config.ini)."""
    return module_dir(module_file).joinpath(*parts)  # carpeta del módulo + las partes indicadas
