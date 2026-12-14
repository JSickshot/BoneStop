"""Diálogo de gestión de mesas (agregar, renombrar, eliminar).

Extraído de ``ui/panel_ordenes.py`` sin cambios de comportamiento. Las
operaciones de BD que fallan ahora se registran con ``logger.exception``
(antes se propagaban sin log).
"""

import logging

from PyQt5.QtCore import Qt
from PyQt5.QtGui import QFont
from PyQt5.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from core.db import DB
from core.logging_config import setup_logging
from ui.styles import C

setup_logging()
logger = logging.getLogger(__name__)


class DialogMesas(QDialog):
    """Gestión de mesas: agregar, renombrar y eliminar."""
    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle("Gestionar Mesas")
        self.setMinimumWidth(400)
        self.setMinimumHeight(480)
        self._build()
        self._cargar()

    def _build(self):
        lay = QVBoxLayout(self)
        lay.setSpacing(12)

        lbl = QLabel("Mesas registradas")
        lbl.setFont(QFont("Arial", 13, QFont.Bold))

        self.tabla = QTableWidget()
        self.tabla.setColumnCount(2)
        self.tabla.setHorizontalHeaderLabels(["Nombre", "Acciones"])
        self.tabla.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.tabla.setColumnWidth(1, 180)
        self.tabla.verticalHeader().setVisible(False)
        self.tabla.setEditTriggers(QTableWidget.NoEditTriggers)
        self.tabla.setSelectionBehavior(QTableWidget.SelectRows)
        self.tabla.setAlternatingRowColors(True)
        self.tabla.setStyleSheet(f"""
            QTableWidget {{
                background-color: {C['surface']};
                alternate-background-color: {C['surface2']};
                color: {C['text']};
                border: none;
                border-radius: 8px;
            }}
            QTableWidget::item {{ padding: 6px 10px; border-bottom: 1px solid {C['border']}; }}
            QTableWidget::item:selected {{ background-color: {C['rojo']}; color: white; }}
            QHeaderView::section {{
                background-color: {C['surface2']}; color: {C['text_muted']};
                border: none; border-bottom: 2px solid {C['rojo']};
                padding: 8px 10px; font-weight: bold; font-size: 11px;
            }}
        """)

        # Fila para agregar nueva mesa
        add_row = QHBoxLayout()
        self.inp_nueva = QLineEdit()
        self.inp_nueva.setPlaceholderText("Nombre de la nueva mesa...")
        self.inp_nueva.setFixedHeight(36)
        btn_add = QPushButton("Agregar")
        btn_add.setObjectName("btn_primary")
        btn_add.setFixedHeight(36)
        btn_add.clicked.connect(self._agregar)
        add_row.addWidget(self.inp_nueva)
        add_row.addWidget(btn_add)

        btn_cerrar = QPushButton("Cerrar")
        btn_cerrar.setFixedHeight(36)
        btn_cerrar.clicked.connect(self.accept)

        lay.addWidget(lbl)
        lay.addWidget(self.tabla)
        lay.addLayout(add_row)
        lay.addWidget(btn_cerrar, alignment=Qt.AlignRight)

    def _cargar(self):
        mesas = DB.fetchall("SELECT * FROM mesas WHERE activa=1 ORDER BY nombre")
        self.tabla.setRowCount(len(mesas))
        for i, mesa in enumerate(mesas):
            nombre_item = QTableWidgetItem(mesa["nombre"])
            self.tabla.setItem(i, 0, nombre_item)
            self.tabla.setRowHeight(i, 40)

            w = QWidget()
            bl = QHBoxLayout(w)
            bl.setContentsMargins(4, 4, 4, 4)
            bl.setSpacing(4)

            btn_e = QPushButton("Renombrar")
            btn_e.setFixedHeight(30)
            btn_e.setMinimumWidth(80)
            btn_e.setStyleSheet(f"background:{C['surface2']}; color:{C['text']}; border:1px solid {C['border']}; border-radius:5px; font-size:12px; font-weight:bold; padding: 0 8px;")
            btn_e.clicked.connect(lambda _, mid=mesa["id"], mnombre=mesa["nombre"]: self._renombrar(mid, mnombre))

            btn_d = QPushButton("Eliminar")
            btn_d.setFixedHeight(30)
            btn_d.setMinimumWidth(70)
            btn_d.setStyleSheet(f"background:{C['rojo']}; color:white; border:none; border-radius:5px; font-size:12px; font-weight:bold; padding: 0 8px;")
            btn_d.clicked.connect(lambda _, mid=mesa["id"]: self._eliminar(mid))

            bl.addWidget(btn_e)
            bl.addWidget(btn_d)
            self.tabla.setCellWidget(i, 1, w)

    def _agregar(self):
        nombre = self.inp_nueva.text().strip()
        if not nombre:
            QMessageBox.warning(self, "Error", "Escribe un nombre para la mesa.")
            return
        try:
            # Verificar que no exista
            existe = DB.fetchone("SELECT id FROM mesas WHERE nombre=?", (nombre,))
            if existe:
                QMessageBox.warning(self, "Error", f"Ya existe una mesa llamada '{nombre}'.")
                return
            DB.execute("INSERT INTO mesas (nombre) VALUES (?)", (nombre,), commit=True)
        except Exception:
            logger.exception("Error al agregar la mesa")
            QMessageBox.critical(self, "Error", "No se pudo agregar la mesa.")
            return
        self.inp_nueva.clear()
        self._cargar()

    def _renombrar(self, mid, nombre_actual):
        from PyQt5.QtWidgets import QInputDialog
        nuevo, ok = QInputDialog.getText(
            self, "Renombrar mesa", "Nuevo nombre:", text=nombre_actual
        )
        if ok and nuevo.strip():
            try:
                DB.execute("UPDATE mesas SET nombre=? WHERE id=?", (nuevo.strip(), mid), commit=True)
            except Exception:
                logger.exception("Error al renombrar la mesa %s", mid)
                QMessageBox.critical(self, "Error", "No se pudo renombrar la mesa.")
                return
            self._cargar()

    def _eliminar(self, mid):
        r = QMessageBox.question(
            self, "Eliminar mesa",
            "Eliminar esta mesa? Las ordenes existentes no se veran afectadas.",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No
        )
        if r == QMessageBox.Yes:
            try:
                DB.execute("UPDATE mesas SET activa=0 WHERE id=?", (mid,), commit=True)
            except Exception:
                logger.exception("Error al eliminar la mesa %s", mid)
                QMessageBox.critical(self, "Error", "No se pudo eliminar la mesa.")
                return
            self._cargar()
