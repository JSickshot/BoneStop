"""Impresora térmica LOCAL para BoneStop POS.

Interfaz común para imprimir tickets de venta y de cocina sin depender de
ningún servidor, nube ni telemetría. Todo es local.

Backends (según PRINTER_TYPE):
- "dummy"   (por defecto): guarda el ticket como .txt en tickets/ y devuelve True.
- "usb":     python-escpos, impresora USB por Vendor/Product ID.
- "network": python-escpos, impresora de red por host/puerto.
- "windows": win32print en modo raw (solo Windows).

Configuración: se lee primero de ``core.config`` si existe (atributos en
MAYÚSCULAS) y si no, de variables de entorno (o de un archivo .env cargado
por quien arranque la app). No hay secretos aquí: solo parámetros de
conexión local a la impresora.

Si PRINTER_ENABLED es falso, las funciones devuelven False sin fallar:
el cobro nunca debe romperse por la impresora.
"""

from __future__ import annotations

import os
import sys
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

# ---------------------------------------------------------------------------
# Configuración
# ---------------------------------------------------------------------------

_RAIZ = Path(__file__).resolve().parent.parent


def _cfg(nombre: str, defecto=None):
    """Lee una variable de config: primero core.config, luego entorno."""
    try:
        import core.config as _config  # type: ignore

        valor = getattr(_config, nombre, None)
        if valor is not None:
            return valor
    except ImportError:
        pass
    except Exception:
        pass
    return os.getenv(nombre, defecto)


def _cfg_bool(nombre: str, defecto: bool = False) -> bool:
    valor = _cfg(nombre, None)
    if valor is None:
        return defecto
    if isinstance(valor, bool):
        return valor
    return str(valor).strip().lower() in ("1", "true", "si", "sí", "yes", "on")


def _cfg_int(nombre: str, defecto: int) -> int:
    try:
        return int(_cfg(nombre, defecto))
    except (TypeError, ValueError):
        return defecto


def _config_impresora() -> dict:
    """Configuración efectiva de la impresora (se relee en cada llamada)."""
    tickets_dir = _cfg("PRINTER_TICKETS_DIR", None)
    return {
        "enabled": _cfg_bool("PRINTER_ENABLED", False),
        "tipo": str(_cfg("PRINTER_TYPE", "dummy") or "dummy").strip().lower(),
        "usb_vendor_id": _cfg("PRINTER_USB_VENDOR_ID", None),
        "usb_product_id": _cfg("PRINTER_USB_PRODUCT_ID", None),
        "network_host": _cfg("PRINTER_NETWORK_HOST", None),
        "network_port": _cfg_int("PRINTER_NETWORK_PORT", 9100),
        "width": max(20, _cfg_int("PRINTER_WIDTH", 42)),
        "copies": max(1, _cfg_int("PRINTER_COPIES", 1)),
        "tickets_dir": Path(tickets_dir) if tickets_dir else (_RAIZ / "tickets"),
    }


# Último mensaje de error/info, para quien quiera mostrarlo en la UI.
ULTIMO_MENSAJE = ""


def _set_mensaje(msg: str) -> None:
    global ULTIMO_MENSAJE
    ULTIMO_MENSAJE = msg


def ultimo_mensaje() -> str:
    """Devuelve el mensaje de la última operación de impresión."""
    return ULTIMO_MENSAJE


# ---------------------------------------------------------------------------
# Formato de tickets (texto plano, ancho configurable)
# ---------------------------------------------------------------------------

NOMBRE_RESTAURANTE = "BONESTOP"


def _dinero(valor) -> Decimal:
    """Convierte a Decimal de forma segura (2 decimales al formatear)."""
    try:
        return Decimal(str(valor))
    except (InvalidOperation, TypeError, ValueError):
        return Decimal("0")


def _fmt(valor) -> str:
    return f"${_dinero(valor):,.2f}"


def _linea(texto: str = "", ancho: int = 42) -> str:
    return texto[:ancho]


def _centrado(texto: str, ancho: int = 42) -> str:
    return texto[:ancho].center(ancho)


def _separador(ancho: int = 42) -> str:
    return "-" * ancho


def _folio_orden(orden: dict) -> str:
    for clave in ("folio", "folio_dia", "id"):
        if orden.get(clave) not in (None, ""):
            return str(orden[clave])
    return "S/F"


def _fecha_orden(orden: dict) -> str:
    fecha = orden.get("fecha") or orden.get("creada_en") or orden.get("creado_en")
    if isinstance(fecha, datetime):
        return fecha.strftime("%d/%m/%Y %H:%M")
    if fecha:
        return str(fecha)[:16]
    return datetime.now().strftime("%d/%m/%Y %H:%M")


def _items_orden(orden: dict) -> list:
    items = orden.get("items") or orden.get("detalles") or []
    normalizados = []
    for it in items:
        if not isinstance(it, dict):
            continue
        nombre = it.get("nombre") or it.get("platillo") or it.get("producto") or "Item"
        cantidad = it.get("cantidad", 1)
        try:
            cantidad = int(cantidad)
        except (TypeError, ValueError):
            cantidad = 1
        precio = _dinero(it.get("precio_unit", it.get("precio", 0)))
        subtotal = it.get("subtotal")
        subtotal = _dinero(subtotal) if subtotal is not None else precio * cantidad
        normalizados.append(
            {"nombre": str(nombre), "cantidad": cantidad, "precio": precio, "subtotal": subtotal}
        )
    return normalizados


def _total_orden(orden: dict, items: list) -> Decimal:
    if orden.get("total") is not None:
        return _dinero(orden["total"])
    return sum((i["subtotal"] for i in items), Decimal("0"))


def formatear_ticket_venta(orden: dict, ancho: int = 42) -> str:
    """Texto del ticket de venta (sin datos sensibles)."""
    items = _items_orden(orden)
    total = _total_orden(orden, items)
    folio = _folio_orden(orden)
    mesa = orden.get("mesa") or "Para llevar"
    if isinstance(mesa, dict):
        mesa = mesa.get("nombre", "Para llevar")
    metodo = orden.get("metodo_pago") or orden.get("metodo") or "Efectivo"

    lineas = [
        _centrado(NOMBRE_RESTAURANTE, ancho),
        _centrado("Ticket de venta", ancho),
        _separador(ancho),
        f"Folio: {folio}",
        f"Fecha: {_fecha_orden(orden)}",
        f"Mesa: {mesa}",
        _separador(ancho),
    ]
    for it in items:
        importe = _fmt(it["subtotal"])
        # "2 x Boneless BBQ ......... $160.00"
        izquierda = f"{it['cantidad']} x {it['nombre']}"
        espacio = ancho - len(importe)
        if len(izquierda) > espacio:
            lineas.append(_linea(izquierda, ancho))
            lineas.append(importe.rjust(ancho))
        else:
            lineas.append(izquierda.ljust(espacio) + importe)
    lineas += [
        _separador(ancho),
        f"TOTAL: {_fmt(total)}".rjust(ancho),
        f"Pago: {metodo}",
        "",
        _centrado("Gracias por su visita", ancho),
        "",
    ]
    return "\n".join(lineas)


def formatear_ticket_cocina(orden: dict, ancho: int = 42) -> str:
    """Texto del ticket de cocina (sin precios)."""
    items = _items_orden(orden)
    folio = _folio_orden(orden)
    mesa = orden.get("mesa") or "Para llevar"
    if isinstance(mesa, dict):
        mesa = mesa.get("nombre", "Para llevar")
    notas = orden.get("notas") or ""

    lineas = [
        _centrado("*** COCINA ***", ancho),
        _separador(ancho),
        f"Folio: {folio}",
        f"Mesa: {mesa}",
        f"Hora: {_fecha_orden(orden)}",
        _separador(ancho),
    ]
    for it in items:
        lineas.append(f"{it['cantidad']} x {it['nombre']}")
    if notas:
        lineas += [_separador(ancho), f"Notas: {notas}"]
    lineas += [_separador(ancho), ""]
    return "\n".join(lineas)


# ---------------------------------------------------------------------------
# Backends
# ---------------------------------------------------------------------------

def _guardar_dummy(texto: str, prefijo: str, folio: str) -> Path:
    """Backend dummy: guarda el ticket como .txt en tickets/."""
    cfg = _config_impresora()
    carpeta = cfg["tickets_dir"]
    carpeta.mkdir(parents=True, exist_ok=True)
    sello = datetime.now().strftime("%Y%m%d_%H%M%S")
    folio_seguro = "".join(c for c in str(folio) if c.isalnum() or c in "-_") or "S-F"
    ruta = carpeta / f"{prefijo}_{folio_seguro}_{sello}.txt"
    ruta.write_text(texto + "\n", encoding="utf-8")
    return ruta


def _imprimir_escpos(texto: str, cfg: dict) -> bool:
    """Backend python-escpos (USB o red)."""
    try:
        from escpos.printer import Network, Usb
    except ImportError:
        _set_mensaje(
            "python-escpos no está instalado. Instala con: pip install python-escpos"
        )
        return False

    tipo = cfg["tipo"]
    try:
        if tipo == "usb":
            vendor = cfg["usb_vendor_id"]
            product = cfg["usb_product_id"]
            if not vendor or not product:
                _set_mensaje(
                    "Faltan PRINTER_USB_VENDOR_ID y PRINTER_USB_PRODUCT_ID en la config."
                )
                return False
            impresora = Usb(int(str(vendor), 0), int(str(product), 0))
        elif tipo == "network":
            host = cfg["network_host"]
            if not host:
                _set_mensaje("Falta PRINTER_NETWORK_HOST en la config.")
                return False
            impresora = Network(host, cfg["network_port"])
        else:  # pragma: no cover - tipo no soportado por escpos
            _set_mensaje(f"Tipo de impresora no soportado por escpos: {tipo}")
            return False
        impresora.text(texto + "\n")
        try:
            impresora.cut()
        except Exception:
            pass  # cortar papel es opcional
        try:
            impresora.close()
        except Exception:
            pass
        return True
    except Exception as exc:  # noqa: BLE001 - la impresora no debe tumbar el cobro
        _set_mensaje(f"Error al imprimir ({tipo}): {exc}")
        return False


def _imprimir_windows(texto: str, cfg: dict) -> bool:
    """Backend win32print en modo raw (solo Windows)."""
    if sys.platform != "win32":
        _set_mensaje("El tipo 'windows' (win32print) solo funciona en Windows.")
        return False
    try:
        import win32print  # type: ignore
    except ImportError:
        _set_mensaje(
            "pywin32 no está instalado. Instala con: pip install pywin32"
        )
        return False
    try:
        nombre = win32print.GetDefaultPrinter()
        handle = win32print.OpenPrinter(nombre)
        try:
            win32print.StartDocPrinter(handle, 1, ("BoneStop ticket", None, "RAW"))
            win32print.StartPagePrinter(handle)
            win32print.WritePrinter(handle, texto.encode("cp850", errors="replace"))
            win32print.EndPagePrinter(handle)
            win32print.EndDocPrinter(handle)
        finally:
            win32print.ClosePrinter(handle)
        return True
    except Exception as exc:  # noqa: BLE001
        _set_mensaje(f"Error al imprimir (windows): {exc}")
        return False


def _enviar_a_backend(texto: str, prefijo: str, folio: str) -> bool:
    """Despacha el texto al backend configurado, PRINTER_COPIES veces."""
    cfg = _config_impresora()
    tipo = cfg["tipo"]
    ok = True
    for _ in range(cfg["copies"]):
        if tipo == "dummy":
            ruta = _guardar_dummy(texto, prefijo, folio)
            _set_mensaje(f"Ticket guardado en: {ruta}")
        elif tipo in ("usb", "network"):
            ok = _imprimir_escpos(texto, cfg) and ok
        elif tipo == "windows":
            ok = _imprimir_windows(texto, cfg) and ok
        else:
            _set_mensaje(f"Tipo de impresora desconocido: {tipo} (usa usb|network|windows|dummy)")
            return False
    return ok


# ---------------------------------------------------------------------------
# Interfaz pública
# ---------------------------------------------------------------------------

def _habilitada() -> bool:
    cfg = _config_impresora()
    if not cfg["enabled"]:
        _set_mensaje("impresora desactivada")
        return False
    return True


def imprimir_ticket_venta(orden: dict) -> bool:
    """Imprime el ticket de venta de una orden. Nunca lanza excepciones."""
    try:
        if not _habilitada():
            return False
        texto = formatear_ticket_venta(orden, _config_impresora()["width"])
        return _enviar_a_backend(texto, "venta", _folio_orden(orden))
    except Exception as exc:  # noqa: BLE001
        _set_mensaje(f"Error inesperado al imprimir ticket de venta: {exc}")
        return False


def imprimir_ticket_cocina(orden: dict) -> bool:
    """Imprime el ticket de cocina de una orden. Nunca lanza excepciones."""
    try:
        if not _habilitada():
            return False
        texto = formatear_ticket_cocina(orden, _config_impresora()["width"])
        return _enviar_a_backend(texto, "cocina", _folio_orden(orden))
    except Exception as exc:  # noqa: BLE001
        _set_mensaje(f"Error inesperado al imprimir ticket de cocina: {exc}")
        return False


def imprimir_texto(texto: str) -> bool:
    """Imprime texto libre tal cual. Nunca lanza excepciones."""
    try:
        if not _habilitada():
            return False
        return _enviar_a_backend(str(texto), "texto", "manual")
    except Exception as exc:  # noqa: BLE001
        _set_mensaje(f"Error inesperado al imprimir texto: {exc}")
        return False


def probar_impresora() -> dict:
    """Prueba la impresora con un ticket de ejemplo.

    Devuelve {'ok': bool, 'tipo': str, 'mensaje': str}.
    En modo dummy genera el .txt de prueba en tickets/.
    """
    cfg = _config_impresora()
    tipo = cfg["tipo"]
    if not cfg["enabled"]:
        return {"ok": False, "tipo": tipo, "mensaje": "impresora desactivada"}
    orden_prueba = {
        "folio": "PRUEBA",
        "mesa": "Mesa prueba",
        "fecha": datetime.now().strftime("%d/%m/%Y %H:%M"),
        "items": [
            {"nombre": "Boneless BBQ", "cantidad": 2, "precio_unit": 80.0},
            {"nombre": "Refresco", "cantidad": 1, "precio_unit": 25.0},
        ],
        "total": 185.0,
        "metodo_pago": "Efectivo",
    }
    ok_venta = imprimir_ticket_venta(orden_prueba)
    ok_cocina = imprimir_ticket_cocina(orden_prueba)
    ok = bool(ok_venta and ok_cocina)
    mensaje = ultimo_mensaje() or ("Prueba OK" if ok else "Falló la prueba")
    return {"ok": ok, "tipo": tipo, "mensaje": mensaje}
