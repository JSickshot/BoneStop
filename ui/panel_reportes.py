from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QTableWidget, QTableWidgetItem, QComboBox, QDateEdit,
    QGroupBox, QFormLayout, QHeaderView, QTabWidget, QFrame,
    QFileDialog, QMessageBox
)
from PyQt5.QtCore import Qt, QDate
from PyQt5.QtGui import QFont, QColor
from datetime import date
import logging
import os
import core.models as m
import core.models as models
from core.logging_config import setup_logging
from ui.styles import C

setup_logging()
logger = logging.getLogger(__name__)

try:
    # reportlab es dependencia del proyecto; si falta, el panel sigue
    # cargando y solo falla la exportación a PDF con un aviso.
    from core.reportes_pdf import generar_pdf_corte, generar_pdf_ventas
except ImportError:  # pragma: no cover - entorno sin reportlab
    generar_pdf_corte = None
    generar_pdf_ventas = None
    logger.warning("reportlab no disponible: la exportacion a PDF esta desactivada")


class PanelReportes(QWidget):
    def __init__(self):
        super().__init__()
        self._build()

    def _build(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 20, 24, 20)
        lay.setSpacing(16)

        titulo = QLabel("Reportes y Cortes")
        titulo.setObjectName("titulo_seccion")
        lay.addWidget(titulo)

        tabs = QTabWidget()
        tabs.addTab(self._tab_corte(), "Corte Diario")
        tabs.addTab(self._tab_ventas(), "Reporte de Ventas")
        lay.addWidget(tabs)

    def _tab_corte(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setSpacing(12)

        hdr = QHBoxLayout()
        lbl = QLabel("Fecha:")
        self.date_corte = QDateEdit()
        self.date_corte.setDate(QDate.currentDate())
        self.date_corte.setCalendarPopup(True)
        self.date_corte.setFixedWidth(140)
        btn = QPushButton("Generar corte")
        btn.setObjectName("btn_primary")
        btn.clicked.connect(self._generar_corte)
        self.btn_pdf_corte = QPushButton("Exportar PDF")
        self.btn_pdf_corte.clicked.connect(self._exportar_pdf_corte)
        self.btn_pdf_corte.setEnabled(False)
        hdr.addWidget(lbl)
        hdr.addWidget(self.date_corte)
        hdr.addWidget(btn)
        hdr.addWidget(self.btn_pdf_corte)
        hdr.addStretch()

        self.metricas_lay = QHBoxLayout()

        self.tabla_corte = QTableWidget()
        self.tabla_corte.setColumnCount(5)
        self.tabla_corte.setHorizontalHeaderLabels(["#", "Mesa", "Mesero", "Método", "Total"])
        self.tabla_corte.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        self.tabla_corte.setColumnWidth(0, 50)
        self.tabla_corte.setColumnWidth(1, 100)
        self.tabla_corte.setColumnWidth(3, 120)
        self.tabla_corte.setColumnWidth(4, 100)
        self.tabla_corte.verticalHeader().setVisible(False)
        self.tabla_corte.setEditTriggers(QTableWidget.NoEditTriggers)
        self.tabla_corte.setAlternatingRowColors(True)
        self.tabla_corte.setStyleSheet(f"alternate-background-color: {C['surface2']};")

        self.lbl_total_corte = QLabel("Total: —")
        self.lbl_total_corte.setFont(QFont("Arial", 18, QFont.Bold))
        self.lbl_total_corte.setStyleSheet(f"color: {C['rojo']};")
        self.lbl_total_corte.setAlignment(Qt.AlignRight)

        lay.addLayout(hdr)
        lay.addLayout(self.metricas_lay)
        lay.addWidget(self.tabla_corte)
        lay.addWidget(self.lbl_total_corte)
        return w

    def _generar_corte(self):
        fecha = self.date_corte.date().toPyDate()
        data = m.corte_caja(str(fecha))
        ordenes = data["ordenes"]

        while self.metricas_lay.count():
            item = self.metricas_lay.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        metodos = {}
        for o in ordenes:
            mp = o["metodo_pago"] or "—"
            metodos[mp] = metodos.get(mp, 0) + float(o["total"])

        cards = [
            ("Órdenes", str(data["num_ordenes"]), C["blue"]),
            ("Total", f"${data['total']:.2f}", C["rojo"]),
            ("Efectivo", f"${metodos.get('efectivo', 0):.2f}", C["green"]),
            ("Tarjeta", f"${metodos.get('tarjeta', 0):.2f}", C["orange"]),
            ("Transferencia", f"${metodos.get('transferencia', 0):.2f}", C["purple"]),
        ]
        for label, valor, color in cards:
            card = self._make_card(label, valor, color)
            self.metricas_lay.addWidget(card)
        self.metricas_lay.addStretch()

        self.tabla_corte.setRowCount(len(ordenes))
        for i, o in enumerate(ordenes):
            self.tabla_corte.setItem(i, 0, QTableWidgetItem(str(o["id"])))
            self.tabla_corte.setItem(i, 1, QTableWidgetItem(o["mesa"] or "—"))
            self.tabla_corte.setItem(i, 2, QTableWidgetItem(o["mesero"] or "—"))
            self.tabla_corte.setItem(i, 3, QTableWidgetItem(o["metodo_pago"] or "—"))
            t = QTableWidgetItem(f"${float(o['total']):.2f}")
            t.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self.tabla_corte.setItem(i, 4, t)
            self.tabla_corte.setRowHeight(i, 36)

        self.lbl_total_corte.setText(f"Total del dia: ${data['total']:.2f}")
        self._ultimo_corte = data
        self.btn_pdf_corte.setEnabled(True)

    def _make_card(self, label, valor, color):
        frame = QFrame()
        frame.setFixedSize(140, 80)
        frame.setStyleSheet(f"""
            QFrame {{
                background-color: {C['surface']};
                border: 1px solid {color};
                border-left: 4px solid {color};
                border-radius: 6px;
            }}
        """)
        lay = QVBoxLayout(frame)
        lay.setContentsMargins(10, 8, 10, 8)
        lbl_val = QLabel(valor)
        lbl_val.setFont(QFont("Arial", 16, QFont.Bold))
        lbl_val.setStyleSheet(f"color: {color}; border: none;")
        lbl_lbl = QLabel(label)
        lbl_lbl.setStyleSheet(f"color: {C['text_muted']}; font-size: 11px; border: none;")
        lay.addWidget(lbl_val)
        lay.addWidget(lbl_lbl)
        return frame

    def _tab_ventas(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setSpacing(12)

        grp = QGroupBox("Filtros")
        fl = QFormLayout(grp)
        self.date_ini = QDateEdit()
        self.date_ini.setDate(QDate.currentDate().addDays(-7))
        self.date_ini.setCalendarPopup(True)
        self.date_ini.setFixedWidth(140)
        self.date_fin = QDateEdit()
        self.date_fin.setDate(QDate.currentDate())
        self.date_fin.setCalendarPopup(True)
        self.date_fin.setFixedWidth(140)
        self.cbo_metodo = QComboBox()
        self.cbo_metodo.addItem("Todos", None)
        self.cbo_metodo.addItems(["efectivo", "tarjeta", "transferencia"])
        self.cbo_usuario = QComboBox()
        self.cbo_usuario.addItem("Todos los meseros", None)
        for u in m.get_usuarios():
            self.cbo_usuario.addItem(u["nombre"], u["id"])

        fl.addRow("Desde:", self.date_ini)
        fl.addRow("Hasta:", self.date_fin)
        fl.addRow("Método de pago:", self.cbo_metodo)
        fl.addRow("Mesero:", self.cbo_usuario)

        btn_gen = QPushButton("Generar reporte")
        btn_gen.setObjectName("btn_primary")
        btn_gen.clicked.connect(self._generar_reporte)
        self.btn_pdf_ventas = QPushButton("Exportar PDF")
        self.btn_pdf_ventas.clicked.connect(self._exportar_pdf_ventas)
        self.btn_pdf_ventas.setEnabled(False)

        self.tabla_ventas = QTableWidget()
        self.tabla_ventas.setColumnCount(5)
        self.tabla_ventas.setHorizontalHeaderLabels(["#", "Mesa", "Mesero", "Método", "Total"])
        self.tabla_ventas.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        self.tabla_ventas.setColumnWidth(0, 50)
        self.tabla_ventas.setColumnWidth(1, 100)
        self.tabla_ventas.setColumnWidth(3, 120)
        self.tabla_ventas.setColumnWidth(4, 100)
        self.tabla_ventas.verticalHeader().setVisible(False)
        self.tabla_ventas.setEditTriggers(QTableWidget.NoEditTriggers)
        self.tabla_ventas.setAlternatingRowColors(True)
        self.tabla_ventas.setStyleSheet(f"alternate-background-color: {C['surface2']};")

        lbl_top = QLabel("Top platillos vendidos")
        lbl_top.setFont(QFont("Arial", 12, QFont.Bold))
        self.tabla_top = QTableWidget()
        self.tabla_top.setColumnCount(3)
        self.tabla_top.setHorizontalHeaderLabels(["Platillo", "Cantidad", "Subtotal"])
        self.tabla_top.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.tabla_top.setColumnWidth(1, 90)
        self.tabla_top.setColumnWidth(2, 110)
        self.tabla_top.verticalHeader().setVisible(False)
        self.tabla_top.setEditTriggers(QTableWidget.NoEditTriggers)
        self.tabla_top.setFixedHeight(200)

        self.lbl_total_ventas = QLabel("Total: —")
        self.lbl_total_ventas.setFont(QFont("Arial", 18, QFont.Bold))
        self.lbl_total_ventas.setStyleSheet(f"color: {C['rojo']};")
        self.lbl_total_ventas.setAlignment(Qt.AlignRight)

        top_lay = QHBoxLayout()
        top_lay.addWidget(grp)
        top_lay.addWidget(btn_gen, alignment=Qt.AlignBottom)
        top_lay.addWidget(self.btn_pdf_ventas, alignment=Qt.AlignBottom)
        top_lay.addStretch()

        lay.addLayout(top_lay)
        lay.addWidget(self.tabla_ventas)
        lay.addWidget(lbl_top)
        lay.addWidget(self.tabla_top)
        lay.addWidget(self.lbl_total_ventas)
        return w

    def _generar_reporte(self):
        f_ini   = self.date_ini.date().toPyDate()
        f_fin   = self.date_fin.date().toPyDate()
        metodo  = self.cbo_metodo.currentData()
        user_id = self.cbo_usuario.currentData()

        data = m.reporte_ventas(str(f_ini), str(f_fin), metodo, user_id)

        self.tabla_ventas.setRowCount(len(data["ordenes"]))
        for i, o in enumerate(data["ordenes"]):
            self.tabla_ventas.setItem(i, 0, QTableWidgetItem(str(o["id"])))
            self.tabla_ventas.setItem(i, 1, QTableWidgetItem(o["mesa"] or "—"))
            self.tabla_ventas.setItem(i, 2, QTableWidgetItem(o["mesero"] or "—"))
            self.tabla_ventas.setItem(i, 3, QTableWidgetItem(o["metodo_pago"] or "—"))
            t = QTableWidgetItem(f"${float(o['total']):.2f}")
            t.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self.tabla_ventas.setItem(i, 4, t)
            self.tabla_ventas.setRowHeight(i, 36)

        platillos = data["por_platillo"]
        self.tabla_top.setRowCount(len(platillos))
        for i, p in enumerate(platillos):
            self.tabla_top.setItem(i, 0, QTableWidgetItem(p["nombre"]))
            cant = QTableWidgetItem(str(p["cantidad"]))
            cant.setTextAlignment(Qt.AlignCenter)
            self.tabla_top.setItem(i, 1, cant)
            sub = QTableWidgetItem(f"${float(p['subtotal']):.2f}")
            sub.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self.tabla_top.setItem(i, 2, sub)
            self.tabla_top.setRowHeight(i, 32)

        self.lbl_total_ventas.setText(
            f"Total ({data['num_ordenes']} ordenes): ${data['total']:.2f}"
        )
        self._ultimo_reporte = data
        self._ultimo_reporte['fecha_ini'] = str(self.date_ini.date().toPyDate())
        self._ultimo_reporte['fecha_fin'] = str(self.date_fin.date().toPyDate())
        self.btn_pdf_ventas.setEnabled(True)

    def _exportar_pdf_corte(self):
        if not hasattr(self, '_ultimo_corte'):
            return
        fecha = self.date_corte.date().toString("yyyy-MM-dd")
        ruta, _ = QFileDialog.getSaveFileName(
            self, "Guardar corte PDF",
            os.path.expanduser(f"~/corte_{fecha}.pdf"),
            "PDF (*.pdf)"
        )
        if not ruta:
            return
        if generar_pdf_corte is None:
            QMessageBox.critical(
                self, "Error",
                "reportlab no esta instalado; no se puede generar el PDF.",
            )
            return
        try:
            generar_pdf_corte(self._ultimo_corte, ruta, fecha)
            QMessageBox.information(self, "Listo", f"PDF guardado en:\n{ruta}")
        except Exception:
            logger.exception("Error al generar el PDF de corte")
            QMessageBox.critical(self, "Error", "No se pudo generar el PDF.")

    def _exportar_pdf_ventas(self):
        if not hasattr(self, '_ultimo_reporte'):
            return
        f_ini = self._ultimo_reporte['fecha_ini']
        f_fin = self._ultimo_reporte['fecha_fin']
        ruta, _ = QFileDialog.getSaveFileName(
            self, "Guardar reporte PDF",
            os.path.expanduser(f"~/reporte_{f_ini}_{f_fin}.pdf"),
            "PDF (*.pdf)"
        )
        if not ruta:
            return
        if generar_pdf_ventas is None:
            QMessageBox.critical(
                self, "Error",
                "reportlab no esta instalado; no se puede generar el PDF.",
            )
            return
        try:
            generar_pdf_ventas(self._ultimo_reporte, ruta, f_ini, f_fin)
            QMessageBox.information(self, "Listo", f"PDF guardado en:\n{ruta}")
        except Exception:
            logger.exception("Error al generar el PDF de ventas")
            QMessageBox.critical(self, "Error", "No se pudo generar el PDF.")
