from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QTableWidget, QTableWidgetItem, QDialog, QFormLayout,
    QLineEdit, QDoubleSpinBox, QComboBox, QTextEdit,
    QMessageBox, QHeaderView, QCheckBox, QGroupBox,
    QScrollArea, QFrame, QSizePolicy
)
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QFont, QColor
import core.models as m
from ui.styles import C


class PanelMenu(QWidget):
    def __init__(self):
        super().__init__()
        self._build()
        self.refrescar()

    def _build(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 20, 24, 20)
        lay.setSpacing(16)

        hdr = QHBoxLayout()
        titulo = QLabel("Gestión del Menú")
        titulo.setObjectName("titulo_seccion")
        btn_nuevo = QPushButton("+ Nuevo platillo")
        btn_nuevo.setObjectName("btn_primary")
        btn_nuevo.clicked.connect(self._nuevo_platillo)
        btn_cat = QPushButton("Categorías")
        btn_cat.clicked.connect(self._gestionar_categorias)
        hdr.addWidget(titulo)
        hdr.addStretch()
        hdr.addWidget(btn_cat)
        hdr.addWidget(btn_nuevo)

        self.tabla = QTableWidget()
        self.tabla.setColumnCount(6)
        self.tabla.setHorizontalHeaderLabels(["ID", "Nombre", "Categoría", "Precio", "Activo", "Acciones"])
        self.tabla.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.tabla.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.tabla.setColumnWidth(0, 50)
        self.tabla.setColumnWidth(3, 90)
        self.tabla.setColumnWidth(4, 60)
        self.tabla.setColumnWidth(5, 160)
        self.tabla.setEditTriggers(QTableWidget.NoEditTriggers)
        self.tabla.setSelectionBehavior(QTableWidget.SelectRows)
        self.tabla.verticalHeader().setVisible(False)
        self.tabla.setAlternatingRowColors(True)
        self.tabla.setStyleSheet(f"alternate-background-color: {C['surface2']};")

        lay.addLayout(hdr)
        lay.addWidget(self.tabla)

    def refrescar(self):
        platillos = m.get_platillos(solo_activos=False)
        self.tabla.setRowCount(len(platillos))
        for row, p in enumerate(platillos):
            self.tabla.setItem(row, 0, QTableWidgetItem(str(p["id"])))
            self.tabla.setItem(row, 1, QTableWidgetItem(p["nombre"]))
            self.tabla.setItem(row, 2, QTableWidgetItem(p["categoria"] or "—"))
            precio = QTableWidgetItem(f"${float(p['precio']):.2f}")
            precio.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self.tabla.setItem(row, 3, precio)
            activo = QTableWidgetItem("Si" if p["activo"] else "No")
            activo.setForeground(QColor(C["green"] if p["activo"] else C["text_muted"]))
            activo.setTextAlignment(Qt.AlignCenter)
            self.tabla.setItem(row, 4, activo)
            self.tabla.setRowHeight(row, 42)

            w = QWidget()
            bl = QHBoxLayout(w)
            bl.setContentsMargins(4, 2, 4, 2)
            bl.setSpacing(6)
            btn_e = QPushButton("Editar")
            btn_e.setFixedHeight(28)
            btn_e.clicked.connect(lambda _, pid=p["id"]: self._editar_platillo(pid))
            btn_d = QPushButton("Eliminar")
            btn_d.setObjectName("btn_danger")
            btn_d.setFixedHeight(28)
            btn_d.clicked.connect(lambda _, pid=p["id"]: self._eliminar_platillo(pid))
            bl.addWidget(btn_e)
            bl.addWidget(btn_d)
            self.tabla.setCellWidget(row, 5, w)

    def _nuevo_platillo(self):
        dlg = DialogPlatillo(self)
        if dlg.exec_() == QDialog.Accepted:
            self.refrescar()

    def _editar_platillo(self, pid):
        dlg = DialogPlatillo(self, pid)
        if dlg.exec_() == QDialog.Accepted:
            self.refrescar()

    def _eliminar_platillo(self, pid):
        r = QMessageBox.question(self, "Confirmar", "¿Desactivar este platillo?",
                                 QMessageBox.Yes | QMessageBox.No)
        if r == QMessageBox.Yes:
            m.eliminar_platillo(pid)
            self.refrescar()

    def _gestionar_categorias(self):
        dlg = DialogCategorias(self)
        dlg.exec_()
        self.refrescar()

class DialogPlatillo(QDialog):
    def __init__(self, parent, pid=None):
        super().__init__(parent)
        self.pid = pid
        self.setWindowTitle("Nuevo platillo" if not pid else "Editar platillo")
        self.setMinimumWidth(560)
        self.setMinimumHeight(600)
        self.opciones_widgets = []
        self._build()
        if pid:
            self._cargar()

    def _build(self):
        lay = QVBoxLayout(self)
        lay.setSpacing(12)

        form = QFormLayout()
        form.setSpacing(10)

        self.inp_nombre = QLineEdit()
        self.inp_desc   = QTextEdit()
        self.inp_desc.setFixedHeight(70)
        self.inp_precio = QDoubleSpinBox()
        self.inp_precio.setRange(0, 99999)
        self.inp_precio.setDecimals(2)
        self.inp_precio.setPrefix("$")
        self.cbo_cat = QComboBox()
        self.chk_activo = QCheckBox("Activo")
        self.chk_activo.setChecked(True)

        cats = m.get_categorias()
        self.cbo_cat.addItem("— Sin categoría —", None)
        for c in cats:
            self.cbo_cat.addItem(c["nombre"], c["id"])

        form.addRow("Nombre:", self.inp_nombre)
        form.addRow("Descripción:", self.inp_desc)
        form.addRow("Precio:", self.inp_precio)
        form.addRow("Categoría:", self.cbo_cat)
        form.addRow("", self.chk_activo)

        grp = QGroupBox("Opciones del platillo")
        grp_lay = QVBoxLayout(grp)

        # Scroll para opciones
        scroll_w = QWidget()
        self.opciones_container = QVBoxLayout(scroll_w)
        self.opciones_container.setSpacing(6)
        self.opciones_container.setContentsMargins(0,0,0,0)
        scroll = QScrollArea()
        scroll.setWidget(scroll_w)
        scroll.setWidgetResizable(True)
        scroll.setMinimumHeight(200)
        scroll.setMaximumHeight(320)
        scroll.setStyleSheet("QScrollArea { border: none; }")

        btn_add_op = QPushButton("+ Agregar opción")
        btn_add_op.clicked.connect(self._agregar_opcion_widget)
        grp_lay.addWidget(scroll)
        grp_lay.addWidget(btn_add_op)

        btns = QHBoxLayout()
        btn_ok = QPushButton("Guardar")
        btn_ok.setObjectName("btn_primary")
        btn_ok.clicked.connect(self._guardar)
        btn_can = QPushButton("Cancelar")
        btn_can.clicked.connect(self.reject)
        btns.addStretch()
        btns.addWidget(btn_can)
        btns.addWidget(btn_ok)

        lay.addLayout(form)
        lay.addWidget(grp)
        lay.addLayout(btns)

    def _agregar_opcion_widget(self, nombre="", valores=""):
        if isinstance(nombre, bool):
            nombre = ""
        if isinstance(valores, bool):
            valores = ""
        frame = QFrame()
        frame.setStyleSheet(f"background:{C['surface2']}; border-radius:5px; padding:4px;")
        fl = QHBoxLayout(frame)
        fl.setContentsMargins(6, 4, 6, 4)
        inp_n = QLineEdit()
        inp_n.setPlaceholderText("Nombre (ej: Salsa)")
        inp_n.setText(nombre or "")
        inp_n.setFixedWidth(160)
        inp_v = QLineEdit()
        inp_v.setPlaceholderText("Valores separados por coma (ej: Roja,Verde)")
        inp_v.setText(valores or "")
        btn_rm = QPushButton("X")
        btn_rm.setFixedSize(28, 28)
        btn_rm.setObjectName("btn_danger")
        fl.addWidget(inp_n)
        fl.addWidget(inp_v)
        fl.addWidget(btn_rm)
        self.opciones_container.addWidget(frame)
        entry = {"nombre": inp_n, "valores": inp_v, "frame": frame}
        self.opciones_widgets.append(entry)
        btn_rm.clicked.connect(lambda: self._remover_opcion(entry))

    def _remover_opcion(self, entry):
        entry["frame"].deleteLater()
        self.opciones_widgets.remove(entry)

    def _cargar(self):
        p = m.get_platillo(self.pid)
        if not p:
            return
        self.inp_nombre.setText(p["nombre"])
        self.inp_desc.setPlainText(p["descripcion"] or "")
        self.inp_precio.setValue(float(p["precio"]))
        self.chk_activo.setChecked(bool(p["activo"]))
        for i in range(self.cbo_cat.count()):
            if self.cbo_cat.itemData(i) == p["categoria_id"]:
                self.cbo_cat.setCurrentIndex(i)
                break
        for op in m.get_opciones_platillo(self.pid):
            self._agregar_opcion_widget(op["nombre"], op["valores"])

    def _guardar(self):
        nombre = self.inp_nombre.text().strip()
        if not nombre:
            QMessageBox.warning(self, "Error", "El nombre es obligatorio.")
            return
        precio = self.inp_precio.value()
        desc   = self.inp_desc.toPlainText().strip()
        cat_id = self.cbo_cat.currentData()
        activo = self.chk_activo.isChecked()

        if self.pid:
            m.actualizar_platillo(self.pid, nombre, desc, precio, cat_id, activo)
            pid = self.pid
        else:
            pid = m.crear_platillo(nombre, desc, precio, cat_id)

        opciones = []
        for entry in self.opciones_widgets:
            n = entry["nombre"].text().strip()
            v = entry["valores"].text().strip()
            if n and v:
                opciones.append({"nombre": n, "valores": v})
        m.guardar_opciones_platillo(pid, opciones)

        self.accept()

class DialogCategorias(QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle("Categorías")
        self.setMinimumWidth(340)
        self._build()
        self._cargar()

    def _build(self):
        lay = QVBoxLayout(self)
        self.lista = QTableWidget()
        self.lista.setColumnCount(2)
        self.lista.setHorizontalHeaderLabels(["Nombre", ""])
        self.lista.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.lista.setColumnWidth(1, 80)
        self.lista.verticalHeader().setVisible(False)
        self.lista.setEditTriggers(QTableWidget.NoEditTriggers)

        row_add = QHBoxLayout()
        self.inp_nueva = QLineEdit()
        self.inp_nueva.setPlaceholderText("Nueva categoría…")
        btn_add = QPushButton("Agregar")
        btn_add.setObjectName("btn_primary")
        btn_add.clicked.connect(self._agregar)
        row_add.addWidget(self.inp_nueva)
        row_add.addWidget(btn_add)

        lay.addWidget(self.lista)
        lay.addLayout(row_add)

    def _cargar(self):
        cats = m.get_categorias()
        self.lista.setRowCount(len(cats))
        for i, c in enumerate(cats):
            self.lista.setItem(i, 0, QTableWidgetItem(c["nombre"]))
            btn = QPushButton("Eliminar")
            btn.setObjectName("btn_danger")
            btn.setFixedHeight(26)
            btn.clicked.connect(lambda _, cid=c["id"]: self._eliminar(cid))
            self.lista.setCellWidget(i, 1, btn)
            self.lista.setRowHeight(i, 36)

    def _agregar(self):
        nombre = self.inp_nueva.text().strip()
        if nombre:
            m.crear_categoria(nombre)
            self.inp_nueva.clear()
            self._cargar()

    def _eliminar(self, cid):
        r = QMessageBox.question(self, "Confirmar", "¿Eliminar categoría?",
                                 QMessageBox.Yes | QMessageBox.No)
        if r == QMessageBox.Yes:
            m.eliminar_categoria(cid)
            self._cargar()