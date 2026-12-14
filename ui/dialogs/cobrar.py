"""Diálogo para cobrar una orden.

Extraído de ``ui/panel_ordenes.py`` sin cambios de comportamiento. El error
al registrar el pago ahora también se registra con ``logger.exception``.
"""

import logging

from PyQt5.QtCore import Qt
from PyQt5.QtGui import QFont
from PyQt5.QtWidgets import (
    QComboBox,
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
)

import core.models as m
from core.logging_config import setup_logging
from ui.styles import C

setup_logging()
logger = logging.getLogger(__name__)


class DialogCobrar(QDialog):
    def __init__(self, parent, oid):
        super().__init__(parent)
        self.oid = oid
        self.setWindowTitle(f"Cobrar orden #{oid}")
        self.setFixedWidth(340)
        lay = QVBoxLayout(self)

        orden = m.get_orden(oid)
        total_lbl = QLabel(f"Total a cobrar: ${float(orden['total']):.2f}")
        total_lbl.setFont(QFont("Arial", 18, QFont.Bold))
        total_lbl.setStyleSheet(f"color: {C['rojo']};")
        total_lbl.setAlignment(Qt.AlignCenter)

        form = QFormLayout()
        self.cbo_pago = QComboBox()
        self.cbo_pago.addItems(["efectivo", "tarjeta", "transferencia"])
        form.addRow("Método de pago:", self.cbo_pago)

        btns = QHBoxLayout()
        btn_can = QPushButton("Cancelar")
        btn_can.clicked.connect(self.reject)
        btn_ok = QPushButton("Confirmar pago")
        btn_ok.setObjectName("btn_success")
        btn_ok.clicked.connect(self._confirmar)
        btns.addStretch()
        btns.addWidget(btn_can)
        btns.addWidget(btn_ok)

        lay.addWidget(total_lbl)
        lay.addSpacing(12)
        lay.addLayout(form)
        lay.addSpacing(12)
        lay.addLayout(btns)

    def _confirmar(self):
        metodo = self.cbo_pago.currentText()
        try:
            m.cambiar_estado_orden(self.oid, "pagada", metodo)
            QMessageBox.information(self, "Listo", f"Orden #{self.oid} marcada como pagada.")
            self.accept()
        except Exception:
            logger.exception("Error al cobrar la orden %s", self.oid)
            QMessageBox.critical(self, "Error", "No se pudo registrar el pago.")
