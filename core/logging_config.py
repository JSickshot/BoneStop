"""Configuración única de logging para BoneStop POS.

Uso en cualquier módulo::

    import logging
    from core.logging_config import setup_logging

    setup_logging()
    logger = logging.getLogger(__name__)

Escribe a ``logs/bonestop.log`` (rotativo: 5 MB, 3 respaldos) y a consola,
con nivel INFO. El formato incluye fecha, nivel y módulo.

REGLA DE PRIVACIDAD: nunca se registra contenido de mensajes de clientes,
contraseñas, tokens ni datos personales. Los logs solo llevan contadores,
identificadores internos (ids de orden/mesa) y mensajes de error genéricos.
"""

import logging
import os
from logging.handlers import RotatingFileHandler

_LOG_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "logs")
_LOG_FILE = os.path.join(_LOG_DIR, "bonestop.log")
_MAX_BYTES = 5 * 1024 * 1024   # 5 MB
_BACKUP_COUNT = 3
_FORMAT = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
_DATE_FORMAT = "%Y-%m-%d %H:%M:%S"

_configurado = False


def setup_logging(nivel=logging.INFO):
    """Configura el logging de la aplicación (idempotente).

    Crea el directorio ``logs/`` si no existe y añade un
    RotatingFileHandler (5 MB, 3 respaldos) más un StreamHandler a consola.
    Llamarlo varias veces no duplica handlers.
    """
    global _configurado
    if _configurado:
        return

    os.makedirs(_LOG_DIR, exist_ok=True)

    formatter = logging.Formatter(_FORMAT, datefmt=_DATE_FORMAT)

    file_handler = RotatingFileHandler(
        _LOG_FILE, maxBytes=_MAX_BYTES, backupCount=_BACKUP_COUNT, encoding="utf-8"
    )
    file_handler.setFormatter(formatter)
    file_handler.setLevel(nivel)

    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)
    console_handler.setLevel(nivel)

    root = logging.getLogger()
    root.setLevel(nivel)
    root.addHandler(file_handler)
    root.addHandler(console_handler)

    _configurado = True


def get_logger(nombre):
    """Atajo: asegura la configuración y devuelve el logger del módulo."""
    setup_logging()
    return logging.getLogger(nombre)
