"""
core/config.py — Configuracion central de BoneStop POS.

Toda la configuracion vive en variables de entorno (archivo .env en la
raiz del proyecto, ver .env.example). Este modulo NO contiene secretos:
si una variable no esta definida, se usa un valor por defecto seguro
o vacio, nunca una clave real.

Uso:
    from core.config import TELEGRAM_BOT_TOKEN, FLASK_PORT
    from core.config import get_flask_secret_key
"""
import logging
import os
import secrets
import sys

log = logging.getLogger("bonestop.config")

# ── Carga del .env (opcional, no rompe si python-dotenv no esta instalado) ──
try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:  # python-dotenv no instalado: solo se usan variables del sistema
    log.debug("python-dotenv no disponible; se leen solo variables de entorno del sistema.")
except Exception as exc:  # noqa: BLE001 - un .env corrupto no debe tumbar la app
    log.warning("No se pudo cargar .env: %s", exc)


def _base_app() -> str:
    """Raiz de la app (compatible con .exe de PyInstaller)."""
    if getattr(sys, "frozen", False):
        return sys._MEIPASS
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _base_datos() -> str:
    """Carpeta donde vive la base de datos (junto al .exe o a la raiz)."""
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _get_str(nombre: str, default: str = "") -> str:
    valor = os.environ.get(nombre)
    if valor is None or valor == "":
        return default
    return valor


def _get_int(nombre: str, default: int) -> int:
    valor = os.environ.get(nombre)
    if valor is None or valor == "":
        return default
    try:
        return int(valor)
    except ValueError:
        log.warning("Variable %s=%r no es un entero; se usa %s.", nombre, valor, default)
        return default


def _get_bool(nombre: str, default: bool = False) -> bool:
    valor = os.environ.get(nombre)
    if valor is None or valor == "":
        return default
    return valor.strip().lower() in ("1", "true", "si", "sí", "yes", "on")


def _get_int_hex(nombre: str, default=None):
    """Entero que puede venir en decimal o hexadecimal (0x...)."""
    valor = os.environ.get(nombre)
    if valor is None or valor == "":
        return default
    try:
        return int(valor, 0)
    except ValueError:
        log.warning("Variable %s=%r no es un entero; se ignora.", nombre, valor)
        return default


# ── Rutas base ───────────────────────────────────────────────────────────────
BASE_DIR = _base_app()
DB_PATH = _get_str("DB_PATH", os.path.join(_base_datos(), "boneless.db"))

# ── Secretos (solo desde entorno; vacios si no estan definidos) ─────────────
TELEGRAM_BOT_TOKEN = _get_str("TELEGRAM_BOT_TOKEN", "")
GROQ_API_KEY = _get_str("GROQ_API_KEY", "")
FLASK_SECRET_KEY = _get_str("FLASK_SECRET_KEY", "") or None

# ── Servidor web Flask ───────────────────────────────────────────────────────
FLASK_HOST = _get_str("FLASK_HOST", "0.0.0.0")
FLASK_PORT = _get_int("FLASK_PORT", 5000)

# ── Horario del restaurante (bot de Telegram) ────────────────────────────────
HORA_APERTURA = _get_int("HORA_APERTURA", 18)
HORA_CIERRE = _get_int("HORA_CIERRE", 23)
DIA_DESCANSO = _get_int("DIA_DESCANSO", 0)  # 0 = lunes

# ── Datos del restaurante ────────────────────────────────────────────────────
RESTAURANT_NAME = _get_str("RESTAURANT_NAME", "BoneStop")
RESTAURANT_ADDRESS = _get_str(
    "RESTAURANT_ADDRESS", "C. Chiapas 3535, Las Garzas, 23079 La Paz, B.C.S."
)
RESTAURANT_PHONE = _get_str("RESTAURANT_PHONE", "612 149 4245")
RESTAURANT_HOURS = _get_str(
    "RESTAURANT_HOURS", "martes a domingo de 6 de la tarde a 11 de la noche"
)

# ── Impresora de tickets ─────────────────────────────────────────────────────
PRINTER_ENABLED = _get_bool("PRINTER_ENABLED", False)
PRINTER_TYPE = _get_str("PRINTER_TYPE", "usb")  # usb | network | dummy
PRINTER_USB_VENDOR_ID = _get_int_hex("PRINTER_USB_VENDOR_ID")
PRINTER_USB_PRODUCT_ID = _get_int_hex("PRINTER_USB_PRODUCT_ID")
PRINTER_NETWORK_HOST = _get_str("PRINTER_NETWORK_HOST", "")
PRINTER_NETWORK_PORT = _get_int("PRINTER_NETWORK_PORT", 9100)
PRINTER_WIDTH = _get_int("PRINTER_WIDTH", 42)
PRINTER_COPIES = _get_int("PRINTER_COPIES", 1)
PRINTER_TICKETS_DIR = _get_str(
    "PRINTER_TICKETS_DIR", os.path.join(_base_datos(), "tickets")
)

# Clave efimera generada en este proceso cuando no hay FLASK_SECRET_KEY.
_GENERATED_FLASK_SECRET = None


def get_flask_secret_key() -> str:
    """Devuelve la clave secreta de Flask.

    Si FLASK_SECRET_KEY esta definida en el entorno (o .env) se usa esa.
    Si no, se genera una clave aleatoria solo para esta ejecucion (modo
    desarrollo) y se emite un warning: las sesiones no sobreviviran a un
    reinicio y NO debe usarse asi en produccion.
    """
    global _GENERATED_FLASK_SECRET
    if FLASK_SECRET_KEY:
        return FLASK_SECRET_KEY
    if _GENERATED_FLASK_SECRET is None:
        _GENERATED_FLASK_SECRET = secrets.token_hex(32)
        log.warning(
            "FLASK_SECRET_KEY no definida: se genero una clave temporal solo "
            "para esta ejecucion (las sesiones web no sobreviviran al reinicio). "
            "Define FLASK_SECRET_KEY en el archivo .env."
        )
    return _GENERATED_FLASK_SECRET
