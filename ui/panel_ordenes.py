"""Panel de órdenes.

Los diálogos viven en ``ui/dialogs/`` (ver ese paquete) y se importan aquí
con los mismos nombres de clase; este módulo solo contiene ``PanelOrdenes``.
"""

import logging

from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtGui import QColor, QFont
from PyQt5.QtWidgets import (
    QComboBox,
    QDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

import core.auth as auth
import core.models as m
from core.logging_config import setup_logging
from ui.dialogs import (
    DialogAgregarItems,
    DialogCobrar,
    DialogMesas,
    DialogNuevaOrden,
    DialogVerOrden,
)
from ui.styles import C, ESTADO_COLOR, ESTADO_LABEL

setup_logging()
logger = logging.getLogger(__name__)

__all__ = [
    "PanelOrdenes",
    "DialogNuevaOrden",
    "DialogAgregarItems",
    "DialogVerOrden",
    "DialogCobrar",
    "DialogMesas",
]


class PanelOrdenes(QWidget):
    def __init__(self):
        super().__init__()
        self.rol = auth.current_user()["rol"]
        self._build()
        self.refrescar()
        self._timer = QTimer(self)
        self._timer.timeout.connect(self.refrescar)
        self._timer.start(30_000)

    def _build(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 20, 24, 20)
        lay.setSpacing(16)

        hdr = QHBoxLayout()
        titulo = QLabel("Órdenes")
        titulo.setObjectName("titulo_seccion")
        self.cbo_filtro = QComboBox()
        self.cbo_filtro.addItems(["Todas", "Pendiente", "En Preparación", "Lista", "Pagada", "Cancelada"])
        self.cbo_filtro.currentIndexChanged.connect(self.refrescar)
        btn_ref = QPushButton("Actualizar")
        btn_ref.clicked.connect(self.refrescar)
        hdr.addWidget(titulo)
        hdr.addStretch()
        hdr.addWidget(QLabel("Filtrar:"))
        hdr.addWidget(self.cbo_filtro)
        hdr.addWidget(btn_ref)
        if self.rol in ("admin", "superuser"):
            btn_mesas = QPushButton("Mesas")
            btn_mesas.clicked.connect(self._gestionar_mesas)
            hdr.addWidget(btn_mesas)
        if self.rol in ("admin", "superuser", "mesero"):
            btn_nueva = QPushButton("+ Nueva orden")
            btn_nueva.setObjectName("btn_primary")
            btn_nueva.clicked.connect(self._nueva_orden)
            hdr.addWidget(btn_nueva)

        self.tabla = QTableWidget()
        self.tabla.setColumnCount(8)
        self.tabla.setHorizontalHeaderLabels(
            ["#", "Mesa", "Mesero", "Estado", "Total", "Metodo pago", "Creada", "Acciones"]
        )
        self.tabla.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        self.tabla.setColumnWidth(0, 46)
        self.tabla.setColumnWidth(1, 100)
        self.tabla.setColumnWidth(3, 120)
        self.tabla.setColumnWidth(4, 90)
        self.tabla.setColumnWidth(5, 120)
        self.tabla.setColumnWidth(6, 148)
        self.tabla.setColumnWidth(7, 360)
        self.tabla.horizontalHeader().setSectionResizeMode(7, QHeaderView.Fixed)
        self.tabla.setEditTriggers(QTableWidget.NoEditTriggers)
        self.tabla.setSelectionBehavior(QTableWidget.SelectRows)
        self.tabla.verticalHeader().setVisible(False)
        self.tabla.setAlternatingRowColors(True)
        self.tabla.setShowGrid(False)
        self.tabla.setStyleSheet(f"""
            QTableWidget {{
                background-color: {C['surface']};
                alternate-background-color: {C['surface2']};
                color: {C['text']};
                border: none;
                border-radius: 8px;
            }}
            QTableWidget::item {{
                padding: 6px 8px;
                border-bottom: 1px solid {C['border']};
            }}
            QTableWidget::item:selected {{
                background-color: {C['rojo']};
                color: white;
            }}
            QHeaderView::section {{
                background-color: {C['surface2']};
                color: {C['text_muted']};
                border: none;
                border-bottom: 2px solid {C['rojo']};
                padding: 8px 8px;
                font-weight: bold;
                font-size: 11px;
                text-transform: uppercase;
                letter-spacing: 1px;
            }}
        """)

        lay.addLayout(hdr)
        lay.addWidget(self.tabla)

    def refrescar(self):
        mapa_filtro = {
            "Todas": None,
            "Pendiente": "pendiente",
            "En Preparación": "en_preparacion",
            "Lista": "lista",
            "Pagada": "pagada",
            "Cancelada": "cancelada",
        }
        estado_filtro = mapa_filtro.get(self.cbo_filtro.currentText())
        ordenes = m.get_ordenes(estado=estado_filtro)
        self.tabla.setRowCount(len(ordenes))

        for row, o in enumerate(ordenes):
            self.tabla.setItem(row, 0, QTableWidgetItem(str(o["folio_dia"] or o["id"])))
            self.tabla.setItem(row, 1, QTableWidgetItem(o["mesa"] or "—"))
            self.tabla.setItem(row, 2, QTableWidgetItem(o["mesero"] or "—"))

            estado_item = QTableWidgetItem(ESTADO_LABEL.get(o["estado"], o["estado"]))
            estado_item.setForeground(QColor(ESTADO_COLOR.get(o["estado"], C["text"])))
            estado_item.setFont(QFont("Arial", 11, QFont.Bold))
            estado_item.setTextAlignment(Qt.AlignCenter)
            self.tabla.setItem(row, 3, estado_item)

            total = QTableWidgetItem(f"${float(o['total']):.2f}")
            total.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self.tabla.setItem(row, 4, total)

            self.tabla.setItem(row, 5, QTableWidgetItem(o["metodo_pago"] or "—"))
            fecha = str(o["creada_en"]) if o["creada_en"] else "—"
            self.tabla.setItem(row, 6, QTableWidgetItem(fecha))
            self.tabla.setRowHeight(row, 54)

            w = QWidget()
            bl = QHBoxLayout(w)
            bl.setContentsMargins(6, 6, 6, 6)
            bl.setSpacing(5)

            def _btn(texto, color, tooltip):
                b = QPushButton(texto)
                b.setFixedHeight(32)
                b.setMinimumWidth(68)
                b.setSizePolicy(b.sizePolicy().Expanding, b.sizePolicy().Fixed)
                b.setToolTip(tooltip)
                b.setStyleSheet(
                    f"QPushButton {{ background:{color}; color:white; border-radius:6px; "
                    f"font-size:11px; font-weight:bold; padding: 0 10px; border: none; }}"
                    f""
                )
                return b

            estado = o["estado"]
            rol = self.rol

            b_ver = _btn("Ver", C["surface2"], "Ver detalle de la orden")
            b_ver.setStyleSheet(
                f"QPushButton {{ background:{C['surface2']}; color:{C['text']}; border:1px solid {C['border']}; "
                f"border-radius:6px; font-size:11px; font-weight:bold; padding: 0 10px; }}"
                f"QPushButton:hover {{ background:{C['border']}; color:white; }}"
            )
            b_ver.clicked.connect(lambda _, oid=o["id"]: self._ver_orden(oid))
            bl.addWidget(b_ver)

            if rol in ("cocina", "admin", "superuser") and estado == "pendiente":
                b = _btn("Prep.", C["orange"], "Marcar en preparacion")
                b.clicked.connect(lambda _, oid=o["id"]: self._cambiar(oid, "en_preparacion"))
                bl.addWidget(b)

            if rol in ("cocina", "admin", "superuser") and estado == "en_preparacion":
                b = _btn("Lista", C["green"], "Marcar como lista para entregar")
                b.clicked.connect(lambda _, oid=o["id"]: self._cambiar(oid, "lista"))
                bl.addWidget(b)

            if rol in ("mesero", "admin", "superuser") and estado in ("pendiente", "en_preparacion"):
                b = _btn("+ Items", C["orange"], "Agregar mas items a la orden")
                b.clicked.connect(lambda _, oid=o["id"]: self._agregar_items(oid))
                bl.addWidget(b)

            if rol in ("mesero", "caja", "admin", "superuser") and estado in ("pendiente", "en_preparacion", "lista"):
                b = _btn("Cobrar", C["blue"], "Registrar pago de la orden")
                b.clicked.connect(lambda _, oid=o["id"]: self._cobrar(oid))
                bl.addWidget(b)

            if rol in ("admin", "superuser", "mesero") and estado in ("pendiente", "en_preparacion", "lista"):
                b = _btn("Cancelar", C["rojo"], "Cancelar esta orden")
                b.clicked.connect(lambda _, oid=o["id"], tot=o["total"]: self._cancelar_orden(oid, tot))
                bl.addWidget(b)

            if rol in ("admin", "superuser"):
                b = _btn("Borrar", "#4A4A4A", "Eliminar orden permanentemente de la BD")
                b.clicked.connect(lambda _, oid=o["id"]: self._borrar_orden(oid))
                bl.addWidget(b)

            self.tabla.setCellWidget(row, 7, w)

    def _nueva_orden(self):
        dlg = DialogNuevaOrden(self)
        if dlg.exec_() == QDialog.Accepted:
            self.refrescar()

    def _ver_orden(self, oid):
        dlg = DialogVerOrden(self, oid)
        dlg.exec_()

    def _cambiar(self, oid, nuevo_estado):
        m.cambiar_estado_orden(oid, nuevo_estado)
        self.refrescar()

    def _agregar_items(self, oid):
        dlg = DialogAgregarItems(self, oid)
        if dlg.exec_() == QDialog.Accepted:
            self.refrescar()

    def _cancelar_orden(self, oid, total):
        r = QMessageBox.warning(
            self, "Cancelar orden",
            f"¿Cancelar esta orden por ${total:.2f}?\n\nEsta acción no se puede deshacer.",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No
        )
        if r == QMessageBox.Yes:
            try:
                m.cambiar_estado_orden(oid, "cancelada")
                QMessageBox.information(self, "Cancelada", "Orden cancelada.")
                self.refrescar()
            except Exception:
                logger.exception("Error al cancelar la orden %s", oid)
                QMessageBox.critical(self, "Error", "No se pudo cancelar la orden.")

    def _cobrar(self, oid):
        dlg = DialogCobrar(self, oid)
        if dlg.exec_() == QDialog.Accepted:
            self.refrescar()

    def _gestionar_mesas(self):
        dlg = DialogMesas(self)
        dlg.exec_()

    def _borrar_orden(self, oid):
        r = QMessageBox.warning(
            self, "Borrar orden",
            f"Borrar permanentemente la orden #{oid}?\n\nEsto elimina la orden y todos sus items de la base de datos.\nEsta accion NO se puede deshacer.",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No
        )
        if r == QMessageBox.Yes:
            try:
                m.borrar_orden_permanente(oid)
                self.refrescar()
            except Exception:
                logger.exception("Error al borrar la orden %s", oid)
                QMessageBox.critical(self, "Error", "No se pudo borrar la orden.")
