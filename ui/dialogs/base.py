"""Base común para los diálogos que arman un carrito de platillos.

Extraído de ``ui/panel_ordenes.py`` para eliminar la duplicación entre
``DialogNuevaOrden`` y ``DialogAgregarItems``: ambas tenían copias idénticas
de ``_cargar_platillos`` / ``_agregar_item`` / ``_refrescar_carrito`` /
``_actualizar_cantidad`` / ``_eliminar_item``.

La lógica del cargo extra por tipo de papa (p. ej. gajo +$15) YA NO se
decide por nombre de platillo aqui: es una regla en BD (columna
``platillos.tiene_cargo_papa`` + tabla ``modificadores_precio``) que
calcula ``core.models.calcular_cargo_extra_opciones``. DialogOpciones
lo calcula con esa misma funcion y aqui solo se suma al precio; el
re-precio al guardar la orden usa la misma funcion, asi lo que se ve en
el carrito es lo que se guarda.

Cada subclase define:
  - ``_ITEMS_ATTR``: nombre del atributo con la lista del carrito
    (``"items_carrito"`` o ``"items_nuevos"``).
  - ``_actualizar_totales(total)``: actualiza sus labels de totales.
  - Los widgets ``self.cbo_cat``, ``self.lista_platillos`` y
    ``self.tabla_carrito``, creados en su propio ``_build()``.
"""

import logging

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (
    QDialog,
    QListWidgetItem,
    QPushButton,
    QSpinBox,
    QTableWidgetItem,
)

import core.models as m
from core.logging_config import setup_logging
from ui.dialogs.opciones import DialogOpciones
from ui.styles import C

setup_logging()
logger = logging.getLogger(__name__)


class BaseDialogCarrito(QDialog):
    """Diálogo con menú a la izquierda y carrito a la derecha."""

    _ITEMS_ATTR = "items_carrito"

    @property
    def _items(self):
        return getattr(self, self._ITEMS_ATTR)

    def _cargar_platillos(self):
        self.lista_platillos.clear()
        cat_id = self.cbo_cat.currentData()
        for p in m.get_platillos():
            if cat_id and p["categoria_id"] != cat_id:
                continue
            item = QListWidgetItem(f"  {p['nombre']}  —  ${float(p['precio']):.2f}")
            item.setData(Qt.UserRole, p)
            self.lista_platillos.addItem(item)

    def _agregar_item(self, list_item=None):
        if isinstance(list_item, bool):
            list_item = None
        if list_item is None:
            sel = self.lista_platillos.currentItem()
        else:
            sel = list_item
        if not sel:
            return
        platillo = sel.data(Qt.UserRole)
        opciones_def = m.get_opciones_platillo(platillo["id"])

        opciones_sel = {}
        if opciones_def:
            dlg = DialogOpciones(self, platillo, opciones_def)
            if dlg.exec_() != QDialog.Accepted:
                return
            opciones_sel = dlg.seleccion

        # Cargo extra por tipo de papa (p. ej. gajo +$15): lo calcula
        # DialogOpciones con la regla de BD (core.models); aqui solo se
        # suma. El re-precio al guardar usa la misma funcion.
        precio_final = float(platillo["precio"])
        cargo_extra = getattr(dlg, "cargo_extra", 0.0) if opciones_def else 0.0
        if cargo_extra > 0:
            precio_final += cargo_extra

        self._items.append({
            "platillo_id": platillo["id"],
            "nombre":      platillo["nombre"],
            "cantidad":    1,
            "precio_unit": precio_final,
            "opciones":    opciones_sel,
        })
        self._refrescar_carrito()

    def _refrescar_carrito(self):
        self.tabla_carrito.setRowCount(len(self._items))
        total = 0
        for i, it in enumerate(self._items):
            self.tabla_carrito.setItem(i, 0, QTableWidgetItem(it["nombre"]))
            ops_str = ", ".join(f"{k}: {v}" for k, v in it["opciones"].items()) if it["opciones"] else "—"
            self.tabla_carrito.setItem(i, 1, QTableWidgetItem(ops_str))

            spin = QSpinBox()
            spin.setRange(1, 99)
            spin.setValue(it["cantidad"])
            spin.valueChanged.connect(lambda val, idx=i: self._actualizar_cantidad(idx, val))
            self.tabla_carrito.setCellWidget(i, 2, spin)

            precio = QTableWidgetItem(f"${it['precio_unit']:.2f}")
            precio.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self.tabla_carrito.setItem(i, 3, precio)

            btn_rm = QPushButton("X")
            btn_rm.setFixedSize(28, 28)
            btn_rm.setStyleSheet(f"color: {C['rojo']}; border:none; font-weight:bold;")
            btn_rm.clicked.connect(lambda _, idx=i: self._eliminar_item(idx))
            self.tabla_carrito.setCellWidget(i, 4, btn_rm)
            self.tabla_carrito.setRowHeight(i, 40)
            total += it["cantidad"] * it["precio_unit"]

        self._actualizar_totales(total)

    def _actualizar_totales(self, total):
        """Hook: cada subclase actualiza sus labels de totales."""
        raise NotImplementedError

    def _actualizar_cantidad(self, idx, val):
        self._items[idx]["cantidad"] = val
        self._refrescar_carrito()

    def _eliminar_item(self, idx):
        self._items.pop(idx)
        self._refrescar_carrito()
