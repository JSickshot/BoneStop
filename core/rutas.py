"""Resolutor unico de rutas base del proyecto BoneStop POS.

Un solo punto de verdad para saber donde vive el codigo y donde viven los
datos (la base SQLite). Los demas modulos deben importar desde aqui en vez
de reimplementar la logica de PyInstaller / script normal.

Reglas:
- base_app(): carpeta del codigo (sys._MEIPASS cuando corre como .exe).
- base_datos(): carpeta de los datos (junto al .exe cuando esta congelado,
  raiz del repo en desarrollo). Aqui vive ``boneless.db``.
- get_base_dir() / BASE_DIR: alias del directorio de datos, que es el que
  casi todo el mundo necesita (DB, logs, tickets).
"""
import os
import sys


def base_app() -> str:
    """Carpeta del codigo (recursos empaquetados)."""
    if getattr(sys, 'frozen', False):
        return sys._MEIPASS
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def base_datos() -> str:
    """Carpeta de los datos (boneless.db, logs)."""
    if getattr(sys, 'frozen', False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def get_base_dir() -> str:
    """Unico resolver de ruta base: devuelve el directorio de datos.

    Equivale a :func:`base_datos`. Se mantiene ``base_datos()`` como alias
    por compatibilidad con el codigo que ya lo usa.
    """
    return base_datos()


# Constante de conveniencia (evaluada al importar; en .exe sys._MEIPASS y
# sys.executable ya estan definidos antes de importar este modulo).
BASE_DIR = get_base_dir()


def ruta_app(*partes) -> str:
    """Ruta dentro de la carpeta del codigo."""
    return os.path.join(base_app(), *partes)


def ruta_datos(*partes) -> str:
    """Ruta dentro de la carpeta de datos."""
    return os.path.join(base_datos(), *partes)
