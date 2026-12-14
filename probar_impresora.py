#!/usr/bin/env python3
"""Prueba de la impresora térmica de BoneStop POS.

Uso:
    python probar_impresora.py

Imprime un ticket de venta y uno de cocina con datos de ejemplo.
Funciona sin impresora física: con PRINTER_TYPE=dummy (por defecto)
guarda los tickets como .txt en tickets/ e imprime la ruta.
"""

import os
import sys
from pathlib import Path

# Permitir ejecutar desde la raíz del proyecto sin instalar nada.
sys.path.insert(0, str(Path(__file__).resolve().parent))

# Por defecto la prueba usa dummy si no hay config, para que funcione
# sin impresora física. Quita estas líneas si ya tienes .env configurado.
os.environ.setdefault("PRINTER_ENABLED", "1")
os.environ.setdefault("PRINTER_TYPE", "dummy")

from core.impresora import (  # noqa: E402
    imprimir_ticket_cocina,
    imprimir_ticket_venta,
    probar_impresora,
    ultimo_mensaje,
)

ORDEN_EJEMPLO = {
    "folio": "PRUEBA-001",
    "mesa": "Mesa 3",
    "fecha": "05/12/2026 22:35",
    "items": [
        {"nombre": "Boneless BBQ", "cantidad": 2, "precio_unit": 80.0},
        {"nombre": "Alitas Mango Habanero", "cantidad": 1, "precio_unit": 95.0},
        {"nombre": "Refresco", "cantidad": 2, "precio_unit": 25.0},
    ],
    "total": 305.0,
    "metodo_pago": "Efectivo",
}


def main() -> int:
    print("== BoneStop POS - Prueba de impresora ==")
    resultado = probar_impresora()
    print(f"Tipo:    {resultado['tipo']}")
    print(f"OK:      {resultado['ok']}")
    print(f"Mensaje: {resultado['mensaje']}")

    if resultado["tipo"] == "dummy" and resultado["ok"]:
        # El backend dummy guarda venta + cocina; mostrar los archivos.
        carpeta = Path(__file__).resolve().parent / "tickets"
        recientes = sorted(
            (p for p in carpeta.glob("*.txt") if "PRUEBA" in p.name),
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )
        print("\nTickets generados (dummy):")
        for ruta in recientes[:2]:
            print(f"  - {ruta}")
            print("    --- contenido ---")
            print("    " + ruta.read_text(encoding="utf-8").replace("\n", "\n    "))
    elif not resultado["ok"]:
        print("\nLa prueba falló. Revisa la configuración en .env")
        print("(PRINTER_ENABLED, PRINTER_TYPE, y según el tipo, los IDs USB")
        print("o el host de red). El cobro no depende de la impresora.")
        return 1

    # Mostrar también las llamadas directas por separado (útil para depurar).
    print("\nLlamadas directas:")
    print(f"  imprimir_ticket_venta : {imprimir_ticket_venta(ORDEN_EJEMPLO)}")
    print(f"  imprimir_ticket_cocina: {imprimir_ticket_cocina(ORDEN_EJEMPLO)}")
    print(f"  último mensaje: {ultimo_mensaje()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
