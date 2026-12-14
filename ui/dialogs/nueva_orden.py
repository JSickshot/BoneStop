"""Diálogo para crear una nueva orden.

Extraído de ``ui/panel_ordenes.py``. Hereda de ``BaseDialogCarrito``
(``ui/dialogs/base.py``), que concentra la lógica compartida del carrito
con ``DialogAgregarItems``.
"""

import logging

from PyQt5.QtCore import Qt
from PyQt5.QtGui import QFont
from PyQt5.QtWidgets import (
    QComboBox,
    QDialog,
    QFormLayout,
    QHeaderView,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QMessageBox,
    QPushButton,
    QSplitter,
    QTableWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

import core.models as m
from core.logging_config import setup_logging
from ui.dialogs.base import BaseDialogCarrito
from ui.styles import C

setup_logging()
logger = logging.getLogger(__name__)


class DialogNuevaOrden(BaseDialogCarrito):
    _ITEMS_ATTR = "items_carrito"

    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle("Nueva Orden")
        self.setMinimumSize(720, 540)
        self.items_carrito = []
        self._build()

    def _build(self):
        lay = QHBoxLayout(self)

        izq = QVBoxLayout()
        izq.setSpacing(8)
        titulo_menu = QLabel("Menú")
        titulo_menu.setFont(QFont("Arial", 14, QFont.Bold))

        self.cbo_cat = QComboBox()
        self.cbo_cat.addItem("Todas las categorías", None)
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

        form = QFormLayout()
        self.cbo_mesa = QComboBox()
        self.cbo_mesa.addItem("— Sin mesa —", None)
        for mesa in m.get_mesas():
            self.cbo_mesa.addItem(mesa["nombre"], mesa["id"])
        self.inp_notas = QTextEdit()
        self.inp_notas.setFixedHeight(60)
        self.inp_notas.setPlaceholderText("Notas generales de la orden…")
        form.addRow("Mesa:", self.cbo_mesa)
        form.addRow("Notas:", self.inp_notas)

        titulo_carrito = QLabel("Carrito")
        titulo_carrito.setFont(QFont("Arial", 14, QFont.Bold))

        self.tabla_carrito = QTableWidget()
        self.tabla_carrito.setColumnCount(5)
        self.tabla_carrito.setHorizontalHeaderLabels(["Platillo", "Opciones", "Cant.", "P.Unit", ""])
        self.tabla_carrito.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.tabla_carrito.setColumnWidth(2, 50)
        self.tabla_carrito.setColumnWidth(3, 75)
        self.tabla_carrito.setColumnWidth(4, 36)
        self.tabla_carrito.verticalHeader().setVisible(False)
        self.tabla_carrito.setEditTriggers(QTableWidget.NoEditTriggers)

        self.lbl_total = QLabel("Total: $0.00")
        self.lbl_total.setFont(QFont("Arial", 16, QFont.Bold))
        self.lbl_total.setStyleSheet(f"color: {C['rojo']};")
        self.lbl_total.setAlignment(Qt.AlignRight)

        btn_cancelar = QPushButton("Cancelar")
        btn_cancelar.clicked.connect(self.reject)
        btn_enviar = QPushButton("Enviar a Cocina")
        btn_enviar.setObjectName("btn_success")
        btn_enviar.clicked.connect(self._enviar)

        btns = QHBoxLayout()
        btns.addStretch()
        btns.addWidget(btn_cancelar)
        btns.addWidget(btn_enviar)

        der.addLayout(form)
        der.addWidget(titulo_carrito)
        der.addWidget(self.tabla_carrito)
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
        self.lbl_total.setText(f"Total: ${total:.2f}")

    def _enviar(self):
        if not self.items_carrito:
            QMessageBox.warning(self, "Error", "Agrega al menos un platillo.")
            return
        mesa_id = self.cbo_mesa.currentData()
        notas = self.inp_notas.toPlainText().strip()
        try:
            oid = m.crear_orden(mesa_id, self.items_carrito, notas)
            orden_nueva = m.get_orden(oid)
            folio = orden_nueva["folio_dia"] if orden_nueva else oid
            QMessageBox.information(self, "Orden enviada", f"Orden #{folio} enviada a cocina.")
            self.accept()
        except Exception:
            logger.exception("Error al crear la orden")
            QMessageBox.critical(self, "Error", "No se pudo crear la orden.")
