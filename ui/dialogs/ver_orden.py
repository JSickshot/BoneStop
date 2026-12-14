"""Diálogo de detalle de una orden (solo lectura).

Extraído de ``ui/panel_ordenes.py`` sin cambios de comportamiento. El
``except`` al parsear las opciones JSON ya no es silencioso: registra el
fallo a nivel debug (sin datos personales) y usa el texto crudo.
"""

import json
import logging

from PyQt5.QtCore import Qt
from PyQt5.QtGui import QFont
from PyQt5.QtWidgets import (
    QDialog,
    QFormLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)

import core.models as m
from core.logging_config import setup_logging
from ui.styles import C, ESTADO_COLOR, ESTADO_LABEL

setup_logging()
logger = logging.getLogger(__name__)


class DialogVerOrden(QDialog):
    def __init__(self, parent, oid):
        super().__init__(parent)
        self.setMinimumWidth(680)
        self.setMinimumHeight(520)
        lay = QVBoxLayout(self)

        orden = m.get_orden(oid)
        self.setWindowTitle(f"Orden #{orden['folio_dia'] or oid}")
        items = m.get_items_orden(oid)

        info = QFormLayout()
        info.addRow("Mesa:", QLabel(orden["mesa"] or "—"))
        info.addRow("Mesero:", QLabel(orden["mesero"] or "—"))
        estado_lbl = QLabel(ESTADO_LABEL.get(orden["estado"], orden["estado"]))
        estado_lbl.setStyleSheet(f"color: {ESTADO_COLOR.get(orden['estado'], C['text'])}; font-weight: bold;")
        info.addRow("Estado:", estado_lbl)
        info.addRow("Creada:", QLabel(str(orden["creada_en"])))
        if orden["notas"]:
            info.addRow("Notas:", QLabel(orden["notas"]))
        lay.addLayout(info)

        tabla = QTableWidget()
        tabla.setColumnCount(4)
        tabla.setHorizontalHeaderLabels(["Platillo", "Opciones", "Cant.", "Subtotal"])
        tabla.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        tabla.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        tabla.setColumnWidth(2, 60)
        tabla.setColumnWidth(3, 90)
        tabla.verticalHeader().setVisible(False)
        tabla.setEditTriggers(QTableWidget.NoEditTriggers)
        tabla.setWordWrap(True)
        tabla.setShowGrid(False)
        tabla.setAlternatingRowColors(True)
        tabla.setStyleSheet(f"""
            QTableWidget {{
                background-color: {C['surface']};
                alternate-background-color: {C['surface2']};
                color: {C['text']};
                border: none;
                border-radius: 8px;
            }}
            QTableWidget::item {{
                padding: 8px 10px;
                border-bottom: 1px solid {C['border']};
            }}
            QHeaderView::section {{
                background-color: {C['surface2']};
                color: {C['text_muted']};
                border: none;
                border-bottom: 2px solid {C['rojo']};
                padding: 8px 10px;
                font-weight: bold;
                font-size: 11px;
            }}
        """)
        tabla.setRowCount(len(items))
        total = 0
        for i, it in enumerate(items):
            tabla.setItem(i, 0, QTableWidgetItem(it["platillo"]))
            try:
                ops = json.loads(it["opciones"] or "{}")
                ops_str = ", ".join(f"{k}: {v}" for k, v in ops.items()) if ops else "—"
            except Exception:
                logger.debug("Opciones de item no son JSON valido; se muestra el texto crudo")
                ops_str = it["opciones"] or "—"
            tabla.setItem(i, 1, QTableWidgetItem(ops_str))
            tabla.setItem(i, 2, QTableWidgetItem(str(it["cantidad"])))
            sub = float(it["precio_unit"]) * it["cantidad"]
            total += sub
            s = QTableWidgetItem(f"${sub:.2f}")
            s.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            tabla.setItem(i, 3, s)
            tabla.resizeRowToContents(i)
        lay.addWidget(tabla)

        lbl_total = QLabel(f"Total: ${total:.2f}")
        lbl_total.setFont(QFont("Arial", 15, QFont.Bold))
        lbl_total.setStyleSheet(f"color: {C['rojo']};")
        lbl_total.setAlignment(Qt.AlignRight)
        lay.addWidget(lbl_total)

        btn_cerrar = QPushButton("Cerrar")
        btn_cerrar.clicked.connect(self.accept)
        lay.addWidget(btn_cerrar, alignment=Qt.AlignRight)
