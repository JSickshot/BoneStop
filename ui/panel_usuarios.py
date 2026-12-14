from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QTableWidget, QTableWidgetItem, QDialog, QFormLayout,
    QLineEdit, QComboBox, QCheckBox, QMessageBox, QHeaderView
)
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QFont, QColor
import core.models as m
from ui.styles import C, ROL_COLOR


class PanelUsuarios(QWidget):
    def __init__(self):
        super().__init__()
        self._build()
        self.refrescar()

    def _build(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 20, 24, 20)
        lay.setSpacing(16)

        hdr = QHBoxLayout()
        titulo = QLabel("Gestión de Usuarios")
        titulo.setObjectName("titulo_seccion")
        self.chk_inactivos = QCheckBox("Ver inactivos")
        self.chk_inactivos.stateChanged.connect(self.refrescar)
        btn_nuevo = QPushButton("+ Nuevo usuario")
        btn_nuevo.setObjectName("btn_primary")
        btn_nuevo.clicked.connect(self._nuevo)
        hdr.addWidget(titulo)
        hdr.addStretch()
        hdr.addWidget(self.chk_inactivos)
        hdr.addWidget(btn_nuevo)

        self.tabla = QTableWidget()
        self.tabla.setColumnCount(6)
        self.tabla.setHorizontalHeaderLabels(["ID", "Nombre", "Usuario", "Rol", "Activo", "Acciones"])
        self.tabla.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.tabla.setColumnWidth(0, 50)
        self.tabla.setColumnWidth(2, 130)
        self.tabla.setColumnWidth(3, 100)
        self.tabla.setColumnWidth(4, 60)
        self.tabla.setColumnWidth(5, 170)
        self.tabla.setEditTriggers(QTableWidget.NoEditTriggers)
        self.tabla.setSelectionBehavior(QTableWidget.SelectRows)
        self.tabla.verticalHeader().setVisible(False)
        self.tabla.setAlternatingRowColors(True)
        self.tabla.setStyleSheet(f"alternate-background-color: {C['surface2']};")

        lay.addLayout(hdr)
        lay.addWidget(self.tabla)

    def refrescar(self):
        solo_activos = not self.chk_inactivos.isChecked()
        usuarios = m.get_usuarios(solo_activos)
        self.tabla.setRowCount(len(usuarios))

        for row, u in enumerate(usuarios):
            self.tabla.setItem(row, 0, QTableWidgetItem(str(u["id"])))
            self.tabla.setItem(row, 1, QTableWidgetItem(u["nombre"]))
            self.tabla.setItem(row, 2, QTableWidgetItem(u["username"]))

            rol_item = QTableWidgetItem(u["rol"].capitalize())
            rol_item.setForeground(QColor(ROL_COLOR.get(u["rol"], C["text"])))
            rol_item.setFont(QFont("Arial", 11, QFont.Bold))
            rol_item.setTextAlignment(Qt.AlignCenter)
            self.tabla.setItem(row, 3, rol_item)

            activo_item = QTableWidgetItem("Si" if u["activo"] else "No")
            activo_item.setForeground(QColor(C["green"] if u["activo"] else C["text_muted"]))
            activo_item.setTextAlignment(Qt.AlignCenter)
            self.tabla.setItem(row, 4, activo_item)

            self.tabla.setRowHeight(row, 42)

            w = QWidget()
            bl = QHBoxLayout(w)
            bl.setContentsMargins(4, 2, 4, 2)
            bl.setSpacing(6)
            btn_e = QPushButton("Editar")
            btn_e.setFixedHeight(28)
            btn_e.clicked.connect(lambda _, uid=u["id"]: self._editar(uid))
            btn_d = QPushButton("Desactivar")
            btn_d.setObjectName("btn_danger")
            btn_d.setFixedHeight(28)
            btn_d.clicked.connect(lambda _, uid=u["id"]: self._desactivar(uid))
            bl.addWidget(btn_e)
            bl.addWidget(btn_d)
            self.tabla.setCellWidget(row, 5, w)

    def _nuevo(self):
        dlg = DialogUsuario(self)
        if dlg.exec_() == QDialog.Accepted:
            self.refrescar()

    def _editar(self, uid):
        dlg = DialogUsuario(self, uid)
        if dlg.exec_() == QDialog.Accepted:
            self.refrescar()

    def _desactivar(self, uid):
        r = QMessageBox.question(self, "Confirmar", "¿Desactivar usuario?",
                                 QMessageBox.Yes | QMessageBox.No)
        if r == QMessageBox.Yes:
            m.eliminar_usuario(uid)
            self.refrescar()


class DialogUsuario(QDialog):
    def __init__(self, parent, uid=None):
        super().__init__(parent)
        self.uid = uid
        self.setWindowTitle("Nuevo usuario" if not uid else "Editar usuario")
        self.setFixedWidth(400)
        self._build()
        if uid:
            self._cargar()

    def _build(self):
        lay = QVBoxLayout(self)
        lay.setSpacing(10)

        form = QFormLayout()
        form.setSpacing(10)

        self.inp_nombre   = QLineEdit()
        self.inp_username = QLineEdit()
        self.inp_password = QLineEdit()
        self.inp_password.setEchoMode(QLineEdit.Password)
        self.inp_password.setPlaceholderText("Dejar vacío para no cambiar" if self.uid else "Contraseña")
        self.cbo_rol = QComboBox()
        self.cbo_rol.addItems(["admin", "superuser", "mesero", "cocina", "caja"])
        self.chk_activo = QCheckBox("Activo")
        self.chk_activo.setChecked(True)

        form.addRow("Nombre completo:", self.inp_nombre)
        form.addRow("Username:", self.inp_username)
        form.addRow("Contraseña:", self.inp_password)
        form.addRow("Rol:", self.cbo_rol)
        form.addRow("", self.chk_activo)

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
        lay.addLayout(btns)

    def _cargar(self):
        usuario = m.DB.fetchone(
            "SELECT * FROM usuarios WHERE id=%s", (self.uid,)
        )
        if not usuario:
            return
        self.inp_nombre.setText(usuario["nombre"])
        self.inp_username.setText(usuario["username"])
        idx = self.cbo_rol.findText(usuario["rol"])
        if idx >= 0:
            self.cbo_rol.setCurrentIndex(idx)
        self.chk_activo.setChecked(bool(usuario["activo"]))

    def _guardar(self):
        nombre   = self.inp_nombre.text().strip()
        username = self.inp_username.text().strip()
        password = self.inp_password.text()
        rol      = self.cbo_rol.currentText()
        activo   = self.chk_activo.isChecked()

        if not nombre or not username:
            QMessageBox.warning(self, "Error", "Nombre y usuario son obligatorios.")
            return
        if not self.uid and not password:
            QMessageBox.warning(self, "Error", "La contraseña es obligatoria para usuarios nuevos.")
            return
        try:
            if self.uid:
                m.actualizar_usuario(self.uid, nombre, rol, activo, password or None)
            else:
                m.crear_usuario(nombre, username, password, rol)
            self.accept()
        except Exception as e:
            QMessageBox.critical(self, "Error", str(e))