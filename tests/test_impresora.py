"""Tests de la impresora térmica (core/impresora.py).

Cubren el backend dummy (por defecto), el modo desactivado y el formato
de los tickets. No requieren impresora física ni python-escpos.
"""

import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core import impresora  # noqa: E402
from core.impresora import (  # noqa: E402
    formatear_ticket_cocina,
    formatear_ticket_venta,
    imprimir_ticket_cocina,
    imprimir_ticket_venta,
    probar_impresora,
)

ORDEN = {
    "folio": "42",
    "mesa": "Mesa 5",
    "fecha": "05/12/2026 20:15",
    "items": [
        {"nombre": "Boneless BBQ", "cantidad": 2, "precio_unit": 80.0},
        {"nombre": "Refresco", "cantidad": 1, "precio_unit": 25.0},
    ],
    "total": 185.0,
    "metodo_pago": "Tarjeta",
}


@pytest.fixture(autouse=True)
def _config_dummy(tmp_path, monkeypatch):
    """Cada test corre con impresora dummy habilitada y tickets en tmp.

    OJO: core.impresora._cfg lee PRIMERO los atributos de core.config,
    que se fijan al importar el modulo; el monkeypatch de variables de
    entorno solo no basta despues del primer test (los valores quedarian
    congelados en el tmp del primer test y en PRINTER_ENABLED=1). Por
    eso tambien se parchean los atributos de core.config en cada test.
    """
    monkeypatch.setenv("PRINTER_ENABLED", "1")
    monkeypatch.setenv("PRINTER_TYPE", "dummy")
    monkeypatch.setenv("PRINTER_TICKETS_DIR", str(tmp_path / "tickets"))
    monkeypatch.setenv("PRINTER_WIDTH", "42")
    monkeypatch.setenv("PRINTER_COPIES", "1")
    import core.config as _config

    monkeypatch.setattr(_config, "PRINTER_ENABLED", True)
    monkeypatch.setattr(_config, "PRINTER_TYPE", "dummy")
    monkeypatch.setattr(_config, "PRINTER_TICKETS_DIR", str(tmp_path / "tickets"))
    monkeypatch.setattr(_config, "PRINTER_WIDTH", 42)
    monkeypatch.setattr(_config, "PRINTER_COPIES", 1)
    yield


def test_dummy_genera_txt_con_folio_y_total(tmp_path):
    assert imprimir_ticket_venta(ORDEN) is True
    archivos = list((tmp_path / "tickets").glob("venta_42_*.txt"))
    assert len(archivos) == 1
    contenido = archivos[0].read_text(encoding="utf-8")
    assert "42" in contenido
    assert "$185.00" in contenido
    assert "Boneless BBQ" in contenido


def test_dummy_cocina_sin_precios(tmp_path):
    assert imprimir_ticket_cocina(ORDEN) is True
    archivos = list((tmp_path / "tickets").glob("cocina_42_*.txt"))
    assert len(archivos) == 1
    contenido = archivos[0].read_text(encoding="utf-8")
    assert "42" in contenido
    assert "Mesa 5" in contenido
    assert "Boneless BBQ" in contenido
    assert "$185.00" not in contenido  # cocina no lleva precios
    assert "TOTAL" not in contenido


def test_disabled_devuelve_false_sin_error(tmp_path, monkeypatch):
    monkeypatch.setenv("PRINTER_ENABLED", "0")
    import core.config as _config

    monkeypatch.setattr(_config, "PRINTER_ENABLED", False)
    assert imprimir_ticket_venta(ORDEN) is False
    assert imprimir_ticket_cocina(ORDEN) is False
    assert impresora.ultimo_mensaje() == "impresora desactivada"
    # No debe generar ningún archivo.
    assert not list((tmp_path / "tickets").glob("*.txt"))


def test_formato_venta_contiene_folio_mesa_items_total():
    texto = formatear_ticket_venta(ORDEN)
    assert "42" in texto
    assert "Mesa 5" in texto
    assert "Boneless BBQ" in texto
    assert "Refresco" in texto
    assert "$185.00" in texto
    assert "Tarjeta" in texto
    assert "Gracias por su visita" in texto


def test_formato_cocina_contiene_folio_mesa_items_sin_total():
    texto = formatear_ticket_cocina(ORDEN)
    assert "42" in texto
    assert "Mesa 5" in texto
    assert "2 x Boneless BBQ" in texto
    assert "$" not in texto


def test_probar_impresora_dummy_ok(tmp_path):
    resultado = probar_impresora()
    assert resultado["ok"] is True
    assert resultado["tipo"] == "dummy"
    assert resultado["mensaje"]
    assert list((tmp_path / "tickets").glob("venta_PRUEBA_*.txt"))


def test_probar_impresora_disabled(monkeypatch):
    monkeypatch.setenv("PRINTER_ENABLED", "0")
    import core.config as _config

    monkeypatch.setattr(_config, "PRINTER_ENABLED", False)
    resultado = probar_impresora()
    assert resultado["ok"] is False
    assert resultado["mensaje"] == "impresora desactivada"


def test_total_se_calcula_si_falta():
    orden = dict(ORDEN)
    orden.pop("total")
    texto = formatear_ticket_venta(orden)
    assert "$185.00" in texto


def test_orden_sin_folio_no_rompe():
    orden = {"mesa": "Mesa 1", "items": [{"nombre": "Agua", "cantidad": 1, "precio_unit": 15}]}
    assert imprimir_ticket_venta(orden) is True
    texto = formatear_ticket_venta(orden)
    assert "$15.00" in texto
