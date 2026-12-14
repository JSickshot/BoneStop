from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QTableWidget, QTableWidgetItem, QHeaderView, QTabWidget
)
from PyQt5.QtCore import Qt, QThread, pyqtSignal
from PyQt5.QtGui import QFont, QColor
from ui.styles import C
from core.ai_insights import resumen_ia


class IAWorker(QThread):
    resultado = pyqtSignal(dict)
    error     = pyqtSignal(str)
    def run(self):
        try:
            self.resultado.emit(resumen_ia())
        except Exception as e:
            self.error.emit(str(e))


class PanelIA(QWidget):
    def __init__(self):
        super().__init__()
        self._worker = None
        self._build()
        self.analizar()

    def _build(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 20, 24, 20)
        lay.setSpacing(16)

        hdr = QHBoxLayout()
        titulo = QLabel("Inteligencia Artificial")
        titulo.setObjectName("titulo_seccion")
        self.btn_ref = QPushButton("Actualizar analisis")
        self.btn_ref.clicked.connect(self.analizar)
        hdr.addWidget(titulo)
        hdr.addStretch()
        hdr.addWidget(self.btn_ref)

        self.lbl_status = QLabel("Analizando datos…")
        self.lbl_status.setStyleSheet(f"color: {C['text_muted']}; font-size: 12px;")

        self.tabs = QTabWidget()
        self.tabs.addTab(self._tab_prediccion(),   "Prediccion ahora")
        self.tabs.addTab(self._tab_horas_pico(),   "Horas pico")
        self.tabs.addTab(self._tab_combos(),       "Combos frecuentes")
        self.tabs.addTab(self._tab_mas_vendidos(), "Mas vendidos")

        lay.addLayout(hdr)
        lay.addWidget(self.lbl_status)
        lay.addWidget(self.tabs)

    def _make_tabla(self, headers):
        t = QTableWidget()
        t.setColumnCount(len(headers))
        t.setHorizontalHeaderLabels(headers)
        t.setEditTriggers(QTableWidget.NoEditTriggers)
        t.setSelectionBehavior(QTableWidget.SelectRows)
        t.verticalHeader().setVisible(False)
        t.setAlternatingRowColors(True)
        t.setStyleSheet(f"alternate-background-color: {C['surface2']};")
        return t

    def _tab_prediccion(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(16, 16, 16, 16)
        self.lbl_pred_titulo = QLabel("—")
        self.lbl_pred_titulo.setFont(QFont("Arial", 14, QFont.Bold))
        self.lbl_pred_titulo.setStyleSheet(f"color: {C['rojo']};")
        self.lbl_pred_aviso = QLabel("")
        self.lbl_pred_aviso.setStyleSheet(f"color: {C['orange']}; font-size: 12px;")
        self.lbl_pred_aviso.setWordWrap(True)
        self.tabla_pred = self._make_tabla(["Platillo", "Precio", "Ventas históricas"])
        self.tabla_pred.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        lay.addWidget(self.lbl_pred_titulo)
        lay.addWidget(self.lbl_pred_aviso)
        lay.addWidget(self.tabla_pred)
        lay.addStretch()
        return w

    def _tab_horas_pico(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(16, 16, 16, 16)
        lbl = QLabel("Horas con más órdenes históricamente")
        lbl.setStyleSheet(f"color: {C['text_muted']}; font-size: 12px;")
        self.tabla_horas = self._make_tabla(["Hora", "Franja", "Órdenes", "Ventas $"])
        self.tabla_horas.setColumnWidth(0, 80)
        self.tabla_horas.setColumnWidth(1, 110)
        self.tabla_horas.setColumnWidth(2, 90)
        self.tabla_horas.horizontalHeader().setSectionResizeMode(3, QHeaderView.Stretch)
        lay.addWidget(lbl)
        lay.addWidget(self.tabla_horas)
        return w

    def _tab_combos(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(16, 16, 16, 16)
        lbl = QLabel("Pares de platillos que se piden juntos con frecuencia")
        lbl.setStyleSheet(f"color: {C['text_muted']}; font-size: 12px;")
        self.tabla_combos = self._make_tabla(["Platillo A", "Platillo B", "Veces", "Sugerencia"])
        self.tabla_combos.horizontalHeader().setSectionResizeMode(3, QHeaderView.Stretch)
        self.tabla_combos.setColumnWidth(2, 60)
        self.lbl_combos_empty = QLabel(
            "Aún no hay suficientes datos.\n"
            "Se necesitan al menos 3 órdenes con platillos en común."
        )
        self.lbl_combos_empty.setStyleSheet(f"color: {C['text_muted']}; font-size: 13px;")
        self.lbl_combos_empty.setAlignment(Qt.AlignCenter)
        self.lbl_combos_empty.hide()
        lay.addWidget(lbl)
        lay.addWidget(self.tabla_combos)
        lay.addWidget(self.lbl_combos_empty)
        return w

    def _tab_mas_vendidos(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(16, 16, 16, 16)
        lbl = QLabel("Top platillos por cantidad de ventas totales")
        lbl.setStyleSheet(f"color: {C['text_muted']}; font-size: 12px;")
        self.tabla_top = self._make_tabla(["#", "Platillo", "Precio", "Unidades vendidas"])
        self.tabla_top.setColumnWidth(0, 40)
        self.tabla_top.setColumnWidth(2, 90)
        self.tabla_top.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        lay.addWidget(lbl)
        lay.addWidget(self.tabla_top)
        return w

    def analizar(self):
        self.btn_ref.setEnabled(False)
        self.lbl_status.setText("Analizando datos…")
        self._worker = IAWorker()
        self._worker.resultado.connect(self._on_resultado)
        self._worker.error.connect(self._on_error)
        self._worker.start()

    def _on_error(self, msg):
        self.lbl_status.setText(f"Error: {msg}")
        self.btn_ref.setEnabled(True)

    def _on_resultado(self, data):
        self.btn_ref.setEnabled(True)
        self.lbl_status.setText(f"Última actualización: {data['generado_en']}")
        self._llenar_prediccion(data["prediccion_ahora"])
        self._llenar_horas(data["horas_pico"])
        self._llenar_combos(data["combos_frecuentes"])
        self._llenar_top(data["mas_vendidos"])

    def _llenar_prediccion(self, pred):
        self.lbl_pred_titulo.setText(f"Esperados — {pred['dia']} {pred['hora']}")
        self.lbl_pred_aviso.setText(
            "" if pred["suficientes_datos"] else
            "Pocos datos aun. La prediccion mejora con mas ventas registradas."
        )
        plats = pred["platillos"]
        self.tabla_pred.setRowCount(len(plats))
        for i, p in enumerate(plats):
            self.tabla_pred.setItem(i, 0, QTableWidgetItem(p["nombre"]))
            pr = QTableWidgetItem(f"${p['precio']:.2f}")
            pr.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self.tabla_pred.setItem(i, 1, pr)
            v = QTableWidgetItem(str(p["ventas_hist"]))
            v.setTextAlignment(Qt.AlignCenter)
            self.tabla_pred.setItem(i, 2, v)
            self.tabla_pred.setRowHeight(i, 38)

    def _llenar_horas(self, horas):
        self.tabla_horas.setRowCount(len(horas))
        max_ord = max((h["ordenes"] for h in horas), default=1)
        for i, h in enumerate(horas):
            self.tabla_horas.setItem(i, 0, QTableWidgetItem(h["hora"]))
            self.tabla_horas.setItem(i, 1, QTableWidgetItem(h["franja"]))
            o = QTableWidgetItem(str(h["ordenes"]))
            o.setTextAlignment(Qt.AlignCenter)
            intensidad = int(h["ordenes"] / max_ord * 160)
            o.setBackground(QColor(intensidad, 0, 0, 80))
            self.tabla_horas.setItem(i, 2, o)
            v = QTableWidgetItem(f"${h['ventas']:.2f}")
            v.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self.tabla_horas.setItem(i, 3, v)
            self.tabla_horas.setRowHeight(i, 36)

    def _llenar_combos(self, combos):
        if not combos:
            self.tabla_combos.hide()
            self.lbl_combos_empty.show()
            return
        self.tabla_combos.show()
        self.lbl_combos_empty.hide()
        self.tabla_combos.setRowCount(len(combos))
        for i, c in enumerate(combos):
            self.tabla_combos.setItem(i, 0, QTableWidgetItem(c["platillo_a"]))
            self.tabla_combos.setItem(i, 1, QTableWidgetItem(c["platillo_b"]))
            cnt = QTableWidgetItem(str(c["ocurrencias"]))
            cnt.setTextAlignment(Qt.AlignCenter)
            cnt.setForeground(QColor(C["green"]))
            cnt.setFont(QFont("Arial", 11, QFont.Bold))
            self.tabla_combos.setItem(i, 2, cnt)
            self.tabla_combos.setItem(i, 3, QTableWidgetItem(c["sugerencia"]))
            self.tabla_combos.setRowHeight(i, 36)

    def _llenar_top(self, top):
        self.tabla_top.setRowCount(len(top))
        for i, p in enumerate(top):
            num = QTableWidgetItem(str(i + 1))
            num.setTextAlignment(Qt.AlignCenter)
            if i == 0:
                num.setForeground(QColor("#FFD700"))
                num.setFont(QFont("Arial", 13, QFont.Bold))
            self.tabla_top.setItem(i, 0, num)
            self.tabla_top.setItem(i, 1, QTableWidgetItem(p["nombre"]))
            pr = QTableWidgetItem(f"${p['precio']:.2f}")
            pr.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self.tabla_top.setItem(i, 2, pr)
            sc = QTableWidgetItem(str(p["score"]))
            sc.setTextAlignment(Qt.AlignCenter)
            sc.setForeground(QColor(C["rojo"]))
            sc.setFont(QFont("Arial", 12, QFont.Bold))
            self.tabla_top.setItem(i, 3, sc)
            self.tabla_top.setRowHeight(i, 38)
