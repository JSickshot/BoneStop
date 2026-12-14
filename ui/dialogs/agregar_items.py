"""Diálogo para agregar items a una orden existente.

Extraído de ``ui/panel_ordenes.py``. Hereda de ``BaseDialogCarrito``
(``ui/dialogs/base.py``), que concentra la lógica compartida del carrito
con ``DialogNuevaOrden``. La única diferencia de comportamiento respecto a
la base es el cálculo de totales: muestra el extra a agregar y el nuevo
total de la orden.
"""

import logging

from PyQt5.QtCore import Qt
from PyQt5.QtGui import QFont
from PyQt5.QtWidgets import (
    QComboBox,
    QDialog,
    QHeaderView,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QMessageBox,
    QPushButton,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

import core.models as m
from core.logging_config import setup_logging
from ui.dialogs.base import BaseDialogCarrito
from ui.styles import C

setup_logging()
logger = logging.getLogger(__name__)


class DialogAgregarItems(BaseDialogCarrito):
    _ITEMS_ATTR = "items_nuevos"

    def __init__(self, parent, oid):
        super().__init__(parent)
        self.oid = oid
        orden = m.get_orden(oid)
        mesa = orden["mesa"] or "Sin mesa"
        self.setWindowTitle(f"Agregar items — Orden #{oid}  ({mesa})")
        self.setMinimumSize(720, 540)
        self.items_nuevos = []
        self._build(orden)

    def _build(self, orden):
        lay = QHBoxLayout(self)

        izq = QVBoxLayout()
        izq.setSpacing(8)

        titulo_menu = QLabel("Menu")
        titulo_menu.setFont(QFont("Arial", 14, QFont.Bold))

        self.cbo_cat = QComboBox()
        self.cbo_cat.addItem("Todas las categorias", None)
        for c in m.get_categorias():
            self.cbo_cat.addItem(c["nombre"], c["id"])
        self.cbo_cat.currentIndexChanged.connect(self._cargar_platillos)

        self.lista_platillos = QListWidget()
        self.lista_platillos.setAlternatingRowColors(True)
        self.lista_platillos.setStyleSheet(f"alternate-background-color: {C['surface2']};")
        self.lista_platillos.itemDoubleClicked.connect(self._agregar_item)

        btn_agregar = QPushButton("+ Agregar al carrito")
        btn_agregar.setObjectName("btn_primary")
        btn_agregar.clicked.connect(self._agregar_item)

        izq.addWidget(titulo_menu)
        izq.addWidget(self.cbo_cat)
        izq.addWidget(self.lista_platillos)
        izq.addWidget(btn_agregar)

        der = QVBoxLayout()
        der.setSpacing(8)

        lbl_actuales = QLabel("Items actuales en la orden:")
        lbl_actuales.setStyleSheet(f"color: {C['text_muted']}; font-size: 12px;")
        items_actuales = m.get_items_orden(self.oid)
        tabla_act = QTableWidget()
        tabla_act.setColumnCount(3)
        tabla_act.setHorizontalHeaderLabels(["Platillo", "Cant.", "Subtotal"])
        tabla_act.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        tabla_act.setColumnWidth(1, 50)
        tabla_act.setColumnWidth(2, 80)
        tabla_act.verticalHeader().setVisible(False)
        tabla_act.setEditTriggers(QTableWidget.NoEditTriggers)
        tabla_act.setFixedHeight(140)
        tabla_act.setRowCount(len(items_actuales))
        for i, it in enumerate(items_actuales):
            tabla_act.setItem(i, 0, QTableWidgetItem(it["platillo"]))
            tabla_act.setItem(i, 1, QTableWidgetItem(str(it["cantidad"])))
            sub = QTableWidgetItem(f"${float(it['precio_unit']) * it['cantidad']:.2f}")
            sub.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            tabla_act.setItem(i, 2, sub)
            tabla_act.setRowHeight(i, 32)

        lbl_nuevos = QLabel("Nuevos items a agregar:")
        lbl_nuevos.setFont(QFont("Arial", 12, QFont.Bold))

        self.tabla_carrito = QTableWidget()
        self.tabla_carrito.setColumnCount(5)
        self.tabla_carrito.setHorizontalHeaderLabels(["Platillo", "Opciones", "Cant.", "P.Unit", ""])
        self.tabla_carrito.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.tabla_carrito.setColumnWidth(2, 50)
        self.tabla_carrito.setColumnWidth(3, 75)
        self.tabla_carrito.setColumnWidth(4, 36)
        self.tabla_carrito.verticalHeader().setVisible(False)
        self.tabla_carrito.setEditTriggers(QTableWidget.NoEditTriggers)

        self.lbl_extra = QLabel("Agregar: $0.00")
        self.lbl_extra.setFont(QFont("Arial", 13, QFont.Bold))
        self.lbl_extra.setStyleSheet(f"color: {C['orange']};")
        self.lbl_extra.setAlignment(Qt.AlignRight)

        total_actual = float(orden["total"])
        self.lbl_total = QLabel(f"Total orden: ${total_actual:.2f}")
        self.lbl_total.setFont(QFont("Arial", 15, QFont.Bold))
        self.lbl_total.setStyleSheet(f"color: {C['rojo']};")
        self.lbl_total.setAlignment(Qt.AlignRight)
        self._total_actual = total_actual

        btns = QHBoxLayout()
        btn_cancelar = QPushButton("Cancelar")
        btn_cancelar.clicked.connect(self.reject)
        btn_enviar = QPushButton("Agregar a la orden")
        btn_enviar.setObjectName("btn_success")
        btn_enviar.clicked.connect(self._confirmar)
        btns.addStretch()
        btns.addWidget(btn_cancelar)
        btns.addWidget(btn_enviar)

        der.addWidget(lbl_actuales)
        der.addWidget(tabla_act)
        der.addWidget(lbl_nuevos)
        der.addWidget(self.tabla_carrito)
        der.addWidget(self.lbl_extra)
        der.addWidget(self.lbl_total)
        der.addLayout(btns)

        left_w = QWidget()
        left_w.setLayout(izq)
        right_w = QWidget()
        right_w.setLayout(der)

        sp = QSplitter(Qt.Horizontal)
        sp.addWidget(left_w)
        sp.addWidget(right_w)
        sp.setSizes([320, 400])
        lay.addWidget(sp)

        self._cargar_platillos()

    def _actualizar_totales(self, total):
        self.lbl_extra.setText(f"Agregar: +${total:.2f}")
        self.lbl_total.setText(f"Total orden: ${self._total_actual + total:.2f}")

    def _confirmar(self):
        if not self.items_nuevos:
            QMessageBox.warning(self, "Sin items", "Agrega al menos un item nuevo.")
            return
        try:
            m.agregar_items_orden(self.oid, self.items_nuevos)
            QMessageBox.information(self, "Listo",
                f"Se agregaron {len(self.items_nuevos)} item(s) a la orden #{self.oid}.")
            self.accept()
        except Exception:
            logger.exception("Error al agregar items a la orden %s", self.oid)
            QMessageBox.critical(self, "Error", "No se pudieron agregar los items.")
