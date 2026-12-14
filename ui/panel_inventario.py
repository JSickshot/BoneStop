from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QTableWidget, QTableWidgetItem, QDialog, QFormLayout,
    QLineEdit, QDoubleSpinBox, QMessageBox, QHeaderView,
    QTabWidget, QComboBox, QFrame, QScrollArea
)
from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtGui import QFont, QColor
import core.models as m
from ui.styles import C


class PanelInventario(QWidget):
    def __init__(self):
        super().__init__()
        self._build()
        self.refrescar()
        self._timer = QTimer(self)
        self._timer.timeout.connect(self.refrescar)
        self._timer.start(30000)
    def _build(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 20, 24, 20)
        lay.setSpacing(16)

        titulo = QLabel("Inventario")
        titulo.setObjectName("titulo_seccion")
        lay.addWidget(titulo)

        self.frame_alertas = QFrame()
        self.frame_alertas.setStyleSheet(f"""
            QFrame {{
                background-color: #3D1A1A;
                border: 1px solid {C['rojo']};
                border-radius: 8px;
            }}
        """)
        al = QVBoxLayout(self.frame_alertas)
        al.setContentsMargins(12, 8, 12, 8)
        self.lbl_alertas = QLabel("")
        self.lbl_alertas.setStyleSheet(f"color: {C['rojo']}; font-weight: bold; font-size: 12px;")
        self.lbl_alertas.setWordWrap(True)
        al.addWidget(self.lbl_alertas)
        self.frame_alertas.hide()
        lay.addWidget(self.frame_alertas)

        self.tabs = QTabWidget()
        self.tabs.addTab(self._tab_ingredientes(), "Ingredientes y Stock")
        self.tabs.addTab(self._tab_recetas(),      "Recetas por Platillo")
        lay.addWidget(self.tabs)

    def _tab_ingredientes(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 12, 0, 0)
        lay.setSpacing(10)

        hdr = QHBoxLayout()
        lbl = QLabel("Registra y actualiza el stock de cada ingrediente.")
        lbl.setStyleSheet(f"color: {C['text_muted']}; font-size: 12px;")
        btn_nuevo = QPushButton("+ Agregar ingrediente")
        btn_nuevo.setObjectName("btn_primary")
        btn_nuevo.clicked.connect(self._nuevo_ingrediente)
        btn_ref = QPushButton("Actualizar")
        btn_ref.setFixedWidth(90)
        btn_ref.setStyleSheet(f"background:{C['surface2']}; color:{C['text']}; border:1px solid {C['border']}; border-radius:4px; padding:4px 8px;")
        btn_ref.clicked.connect(self._cargar_ingredientes)
        hdr.addWidget(lbl)
        hdr.addStretch()
        hdr.addWidget(btn_ref)
        hdr.addWidget(btn_nuevo)

        self.tabla_ing = QTableWidget()
        self.tabla_ing.setColumnCount(6)
        self.tabla_ing.setHorizontalHeaderLabels(["ID", "Ingrediente", "Stock actual", "Unidad", "Stock minimo", "Acciones"])
        self.tabla_ing.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.tabla_ing.setColumnWidth(0, 40)
        self.tabla_ing.setColumnWidth(2, 110)
        self.tabla_ing.setColumnWidth(3, 70)
        self.tabla_ing.setColumnWidth(4, 110)
        self.tabla_ing.setColumnWidth(5, 180)
        self.tabla_ing.setEditTriggers(QTableWidget.NoEditTriggers)
        self.tabla_ing.setSelectionBehavior(QTableWidget.SelectRows)
        self.tabla_ing.verticalHeader().setVisible(False)
        self.tabla_ing.setAlternatingRowColors(True)
        self.tabla_ing.setShowGrid(False)
        self.tabla_ing.setStyleSheet(f"""
            QTableWidget {{
                background-color: {C['surface']};
                alternate-background-color: {C['surface2']};
                color: {C['text']};
                border: none;
                border-radius: 8px;
            }}
            QTableWidget::item {{
                padding: 6px 10px;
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
                padding: 8px 10px;
                font-weight: bold;
                font-size: 11px;
                text-transform: uppercase;
                letter-spacing: 1px;
            }}
        """)

        lay.addLayout(hdr)
        lay.addWidget(self.tabla_ing)
        return w

    def _tab_recetas(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 12, 0, 0)
        lay.setSpacing(10)

        lbl = QLabel("Define que ingredientes consume cada platillo al venderse.")
        lbl.setStyleSheet(f"color: {C['text_muted']}; font-size: 12px;")

        hdr = QHBoxLayout()
        self.cbo_platillo = QComboBox()
        self.cbo_platillo.setMinimumWidth(280)
        self._cargar_combo_platillos()
        btn_editar = QPushButton("Editar receta")
        btn_editar.setObjectName("btn_primary")
        btn_editar.clicked.connect(self._editar_receta)
        hdr.addWidget(QLabel("Platillo:"))
        hdr.addWidget(self.cbo_platillo)
        hdr.addWidget(btn_editar)
        hdr.addStretch()

        self.tabla_rec = QTableWidget()
        self.tabla_rec.setColumnCount(3)
        self.tabla_rec.setHorizontalHeaderLabels(["Ingrediente", "Cantidad", "Unidad"])
        self.tabla_rec.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.tabla_rec.setColumnWidth(1, 100)
        self.tabla_rec.setColumnWidth(2, 80)
        self.tabla_rec.setEditTriggers(QTableWidget.NoEditTriggers)
        self.tabla_rec.verticalHeader().setVisible(False)
        self.tabla_rec.setAlternatingRowColors(True)
        self.tabla_rec.setStyleSheet(f"alternate-background-color: {C['surface2']};")

        self.cbo_platillo.currentIndexChanged.connect(self._ver_receta)

        lay.addWidget(lbl)
        lay.addLayout(hdr)
        lay.addWidget(self.tabla_rec)
        return w

    def _cargar_combo_platillos(self):
        self.cbo_platillo.blockSignals(True)
        self.cbo_platillo.clear()
        for p in m.get_platillos(solo_activos=False):
            self.cbo_platillo.addItem(f"{p['nombre']}  —  {p['categoria'] or 'Sin cat.'}", p["id"])
        self.cbo_platillo.blockSignals(False)

    def _ver_receta(self):
        pid = self.cbo_platillo.currentData()
        if not pid:
            return
        receta = m.get_receta(pid)
        self.tabla_rec.setRowCount(len(receta))
        for i, r in enumerate(receta):
            self.tabla_rec.setItem(i, 0, QTableWidgetItem(r["ingrediente"]))
            cant = float(r["cantidad"])
            txt = f"{int(cant)}" if cant == int(cant) else f"{cant:.2f}"
            item_c = QTableWidgetItem(txt)
            item_c.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self.tabla_rec.setItem(i, 1, item_c)
            self.tabla_rec.setItem(i, 2, QTableWidgetItem(r["unidad"]))
            self.tabla_rec.setRowHeight(i, 36)

    def _editar_receta(self):
        pid = self.cbo_platillo.currentData()
        if not pid:
            return
        nombre = self.cbo_platillo.currentText()
        dlg = DialogReceta(self, pid, nombre)
        if dlg.exec_() == QDialog.Accepted:
            self._ver_receta()

    def refrescar(self):
        self._cargar_ingredientes()
        self._revisar_alertas()
        self._cargar_combo_platillos()
        self._ver_receta()

    def _cargar_ingredientes(self):
        ings    = m.get_ingredientes()
        alertas = {a["nombre"] for a in m.get_ingredientes_con_alerta()}
        self.tabla_ing.setRowCount(len(ings))
        for row, it in enumerate(ings):
            self.tabla_ing.setItem(row, 0, QTableWidgetItem(str(it["id"])))
            self.tabla_ing.setItem(row, 1, QTableWidgetItem(it["nombre"]))

            cant_val = float(it["cantidad"])
            txt = f"{int(cant_val)}" if cant_val == int(cant_val) else f"{cant_val:.2f}"
            cant = QTableWidgetItem(txt)
            cant.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            if it["nombre"] in alertas:
                cant.setForeground(QColor(C["rojo"]))
                cant.setFont(QFont("Arial", 10, QFont.Bold))
            else:
                cant.setForeground(QColor(C["green"]))
            self.tabla_ing.setItem(row, 2, cant)
            self.tabla_ing.setItem(row, 3, QTableWidgetItem(it["unidad"] or "gr"))

            min_val = float(it["stock_minimo"])
            txt_m = f"{int(min_val)}" if min_val == int(min_val) else f"{min_val:.2f}"
            minimo = QTableWidgetItem(txt_m)
            minimo.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self.tabla_ing.setItem(row, 4, minimo)
            self.tabla_ing.setRowHeight(row, 42)

            w = QWidget()
            bl = QHBoxLayout(w)
            bl.setContentsMargins(4, 2, 4, 2)
            bl.setSpacing(6)
            btn_e = QPushButton("Editar")
            btn_e.setFixedHeight(28)
            btn_e.clicked.connect(lambda _, d=dict(it): self._editar_ingrediente(d))
            btn_d = QPushButton("Eliminar")
            btn_d.setObjectName("btn_danger")
            btn_d.setFixedHeight(28)
            btn_d.clicked.connect(lambda _, iid=it["id"]: self._eliminar_ingrediente(iid))
            bl.addWidget(btn_e)
            bl.addWidget(btn_d)
            self.tabla_ing.setCellWidget(row, 5, w)

    def _revisar_alertas(self):
        alertas = m.get_ingredientes_con_alerta()
        if alertas:
            partes = [f"{a['nombre']} ({a['cantidad']:.0f} {a['unidad']})" for a in alertas]
            self.lbl_alertas.setText("STOCK BAJO:  " + "   |   ".join(partes))
            self.frame_alertas.show()
        else:
            self.frame_alertas.hide()

    def _nuevo_ingrediente(self):
        dlg = DialogIngrediente(self)
        if dlg.exec_() == QDialog.Accepted:
            self._cargar_ingredientes()
            self._revisar_alertas()

    def _editar_ingrediente(self, data):
        dlg = DialogIngrediente(self, data)
        if dlg.exec_() == QDialog.Accepted:
            self._cargar_ingredientes()
            self._revisar_alertas()

    def _eliminar_ingrediente(self, iid):
        r = QMessageBox.question(self, "Confirmar",
            "Eliminar este ingrediente?\nSe eliminaran tambien sus recetas asociadas.",
            QMessageBox.Yes | QMessageBox.No)
        if r == QMessageBox.Yes:
            m.eliminar_ingrediente(iid)
            self._cargar_ingredientes()
            self._revisar_alertas()

class DialogIngrediente(QDialog):
    def __init__(self, parent, data=None):
        super().__init__(parent)
        self.iid = data["id"] if data else None
        self.setWindowTitle("Nuevo ingrediente" if not self.iid else "Editar ingrediente")
        self.setFixedWidth(400)
        self._build()
        if data:
            self.inp_nombre.setText(data["nombre"])
            self.inp_cantidad.setValue(float(data["cantidad"]))
            self.inp_unidad.setText(data["unidad"] or "gr")
            self.inp_minimo.setValue(float(data["stock_minimo"]))

    def _build(self):
        lay = QVBoxLayout(self)
        lay.setSpacing(12)

        form = QFormLayout()
        form.setSpacing(10)

        self.inp_nombre   = QLineEdit()
        self.inp_nombre.setPlaceholderText("Ej: Pollo, Papas, Coca Cola")

        self.inp_cantidad = QDoubleSpinBox()
        self.inp_cantidad.setRange(0, 999999)
        self.inp_cantidad.setDecimals(0)

        self.inp_unidad = QLineEdit()
        self.inp_unidad.setPlaceholderText("gr, pza, lt")
        self.inp_unidad.setText("gr")

        self.inp_minimo = QDoubleSpinBox()
        self.inp_minimo.setRange(0, 999999)
        self.inp_minimo.setDecimals(0)

        lbl_ayuda = QLabel("El stock minimo activa la alerta de stock bajo en rojo.")
        lbl_ayuda.setStyleSheet(f"color: {C['text_muted']}; font-size: 11px;")

        form.addRow("Nombre:", self.inp_nombre)
        form.addRow("Stock actual:", self.inp_cantidad)
        form.addRow("Unidad:", self.inp_unidad)
        form.addRow("Stock minimo:", self.inp_minimo)

        btns = QHBoxLayout()
        btn_cancel = QPushButton("Cancelar")
        btn_cancel.clicked.connect(self.reject)
        btn_ok = QPushButton("Guardar")
        btn_ok.setObjectName("btn_primary")
        btn_ok.clicked.connect(self._guardar)
        btns.addStretch()
        btns.addWidget(btn_cancel)
        btns.addWidget(btn_ok)

        lay.addLayout(form)
        lay.addWidget(lbl_ayuda)
        lay.addLayout(btns)

    def _guardar(self):
        nombre = self.inp_nombre.text().strip()
        if not nombre:
            QMessageBox.warning(self, "Error", "El nombre es obligatorio.")
            return
        m.guardar_ingrediente(
            self.iid,
            nombre,
            self.inp_cantidad.value(),
            self.inp_unidad.text().strip() or "gr",
            self.inp_minimo.value(),
        )
        self.accept()

class DialogReceta(QDialog):
    def __init__(self, parent, pid, nombre_platillo):
        super().__init__(parent)
        self.pid = pid
        self.setWindowTitle(f"Receta: {nombre_platillo.split(' — ')[0]}")
        self.setMinimumWidth(520)
        self._filas = []
        self._build()
        self._cargar()

    def _build(self):
        lay = QVBoxLayout(self)
        lay.setSpacing(12)

        lbl = QLabel("Define cuanto consume este platillo de cada ingrediente al venderse una unidad.")
        lbl.setStyleSheet(f"color: {C['text_muted']}; font-size: 12px;")
        lbl.setWordWrap(True)

        self.area_w = QWidget()
        self.contenedor = QVBoxLayout(self.area_w)
        self.contenedor.setSpacing(6)
        self.contenedor.setContentsMargins(0, 0, 0, 0)

        scroll = QScrollArea()
        scroll.setWidget(self.area_w)
        scroll.setWidgetResizable(True)
        scroll.setFixedHeight(240)

        btn_add = QPushButton("+ Agregar ingrediente")
        btn_add.clicked.connect(lambda: self._agregar_fila())

        btns = QHBoxLayout()
        btn_cancel = QPushButton("Cancelar")
        btn_cancel.clicked.connect(self.reject)
        btn_ok = QPushButton("Guardar receta")
        btn_ok.setObjectName("btn_primary")
        btn_ok.clicked.connect(self._guardar)
        btns.addStretch()
        btns.addWidget(btn_cancel)
        btns.addWidget(btn_ok)

        lay.addWidget(lbl)
        lay.addWidget(scroll)
        lay.addWidget(btn_add)
        lay.addLayout(btns)

    def _agregar_fila(self, ing_id=None, cantidad=0):
        ings = m.get_ingredientes()
        if not ings:
            QMessageBox.warning(self, "Sin ingredientes",
                "Primero agrega ingredientes en la pestana Ingredientes y Stock.")
            return

        fila_w = QFrame()
        fila_w.setStyleSheet(f"background:{C['surface2']}; border-radius:5px;")
        fl = QHBoxLayout(fila_w)
        fl.setContentsMargins(8, 4, 8, 4)
        fl.setSpacing(8)

        cbo = QComboBox()
        cbo.setMinimumWidth(220)
        for ing in ings:
            cbo.addItem(f"{ing['nombre']}  ({ing['unidad']})", ing["id"])
        if ing_id:
            for i in range(cbo.count()):
                if cbo.itemData(i) == ing_id:
                    cbo.setCurrentIndex(i)
                    break

        spin = QDoubleSpinBox()
        spin.setRange(0.1, 99999)
        spin.setDecimals(0)
        spin.setValue(float(cantidad) if cantidad else 1)
        spin.setFixedWidth(100)

        btn_rm = QPushButton("X")
        btn_rm.setFixedSize(28, 28)
        btn_rm.setObjectName("btn_danger")

        fl.addWidget(cbo, 1)
        fl.addWidget(spin)

        entry = {"cbo": cbo, "spin": spin, "frame": fila_w}
        self._filas.append(entry)
        btn_rm.clicked.connect(lambda: self._remover_fila(entry))
        fl.addWidget(btn_rm)

        self.contenedor.addWidget(fila_w)

    def _remover_fila(self, entry):
        entry["frame"].deleteLater()
        if entry in self._filas:
            self._filas.remove(entry)

    def _cargar(self):
        receta = m.get_receta(self.pid)
        for r in receta:
            self._agregar_fila(r["ingrediente_id"], r["cantidad"])
        if not receta:
            self._agregar_fila()

    def _guardar(self):
        ingredientes = []
        for f in self._filas:
            iid  = f["cbo"].currentData()
            cant = f["spin"].value()
            if iid and cant > 0:
                ingredientes.append({"ingrediente_id": iid, "cantidad": cant})
        m.guardar_receta(self.pid, ingredientes)
        self.accept()