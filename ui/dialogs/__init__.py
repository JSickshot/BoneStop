"""Diálogos del panel de órdenes (extraídos de ``ui/panel_ordenes.py``)."""

from ui.dialogs.base import BaseDialogCarrito
from ui.dialogs.opciones import DialogOpciones
from ui.dialogs.nueva_orden import DialogNuevaOrden
from ui.dialogs.agregar_items import DialogAgregarItems
from ui.dialogs.ver_orden import DialogVerOrden
from ui.dialogs.cobrar import DialogCobrar
from ui.dialogs.mesas import DialogMesas

__all__ = [
    "BaseDialogCarrito",
    "DialogOpciones",
    "DialogNuevaOrden",
    "DialogAgregarItems",
    "DialogVerOrden",
    "DialogCobrar",
    "DialogMesas",
]
