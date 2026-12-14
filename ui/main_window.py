from PyQt5.QtWidgets import (
    QMainWindow, QWidget, QHBoxLayout, QVBoxLayout,
    QLabel, QListWidget, QListWidgetItem, QStackedWidget,
    QPushButton, QMessageBox, QFrame
)
from PyQt5.QtCore import Qt, QSize
from PyQt5.QtGui import QFont, QPixmap, QIcon
import os, sys
import core.auth as auth
from ui.styles import C, ROL_COLOR
from ui.panel_ordenes    import PanelOrdenes
from ui.panel_menu       import PanelMenu
from ui.panel_usuarios   import PanelUsuarios
from ui.panel_reportes   import PanelReportes
from ui.panel_inventario import PanelInventario
from ui.panel_ia         import PanelIA


def _assets_base():
    return sys._MEIPASS if getattr(sys, "frozen", False) else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


SECCIONES = [
    ("ordenes",    "  Ordenes",       ["admin", "superuser", "mesero", "cocina", "caja"]),
    ("menu",       "  Menu",          ["admin", "superuser"]),
    ("usuarios",   "  Usuarios",      ["admin", "superuser"]),
    ("reportes",   "  Reportes",      ["admin", "superuser", "caja"]),
    ("inventario", "  Inventario",    ["admin", "superuser"]),
    ("ia",         "  IA y Analisis", ["admin", "superuser"]),
]


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.user = auth.current_user()
        self.setWindowTitle(f"BoneStop POS  -  {self.user['nombre']} ({self.user['rol'].capitalize()})")
        _base = _assets_base()
        _ico  = os.path.join(_base, "assets", "logo.ico")
        if not os.path.exists(_ico):
            _ico = os.path.join(_base, "assets", "logo.png")
        if os.path.exists(_ico):
            self.setWindowIcon(QIcon(_ico))
        self.setMinimumSize(1100, 680)
        self._build()

    def _build(self):
        central = QWidget()
        self.setCentralWidget(central)
        root = QHBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        sidebar_w = QWidget()
        sidebar_w.setFixedWidth(210)
        sidebar_w.setStyleSheet(f"background-color: {C['surface']};")
        sb_lay = QVBoxLayout(sidebar_w)
        sb_lay.setContentsMargins(0, 0, 0, 0)
        sb_lay.setSpacing(0)

        header_w = QFrame()
        header_w.setStyleSheet(f"background-color: {C['rojo']}; border: none;")
        header_lay = QVBoxLayout(header_w)
        header_lay.setContentsMargins(8, 10, 8, 10)
        header_lay.setSpacing(4)

        _base     = _assets_base()
        logo_path = os.path.join(_base, "assets", "logo_nobg.png")
        if not os.path.exists(logo_path):
            logo_path = os.path.join(_base, "assets", "logo.png")

        logo_widget = QLabel()
        if os.path.exists(logo_path):
            px = QPixmap(logo_path).scaled(80, 80, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            logo_widget.setPixmap(px)
        else:
            logo_widget.setText("BS")
            logo_widget.setFont(QFont("Arial", 28, QFont.Bold))
        logo_widget.setAlignment(Qt.AlignCenter)
        logo_widget.setStyleSheet("background: transparent;")

        lbl_nombre = QLabel("BoneStop")
        lbl_nombre.setFont(QFont("Arial Black", 13, QFont.Bold))
        lbl_nombre.setStyleSheet("color: white; background: transparent; letter-spacing: 1px;")
        lbl_nombre.setAlignment(Qt.AlignCenter)

        lbl_sub = QLabel("Boneless y French Fries")
        lbl_sub.setFont(QFont("Arial", 8))
        lbl_sub.setStyleSheet("color: rgba(255,255,255,0.75); background: transparent;")
        lbl_sub.setAlignment(Qt.AlignCenter)

        header_lay.addWidget(logo_widget)
        header_lay.addWidget(lbl_nombre)
        header_lay.addWidget(lbl_sub)
        sb_lay.addWidget(header_w)

        user_info = QLabel(f"  {self.user['nombre']}\n  {self.user['rol'].capitalize()}")
        user_info.setFixedHeight(54)
        user_info.setStyleSheet(f"""
            background-color: {C['surface2']};
            color: {ROL_COLOR.get(self.user['rol'], C['text_muted'])};
            font-size: 12px;
            padding: 4px 0;
            border-bottom: 1px solid {C['border']};
        """)
        sb_lay.addWidget(user_info)

        self.nav = QListWidget()
        self.nav.setObjectName("sidebar")
        self.nav.setFocusPolicy(Qt.NoFocus)
        self.stack = QStackedWidget()

        for key, label, roles_permitidos in SECCIONES:
            if self.user["rol"] in roles_permitidos:
                item = QListWidgetItem(label)
                item.setSizeHint(QSize(210, 52))
                item.setData(Qt.UserRole, key)
                self.nav.addItem(item)
                self.stack.addWidget(self._crear_panel(key))

        self.nav.currentRowChanged.connect(self.stack.setCurrentIndex)
        self.nav.setCurrentRow(0)

        sb_lay.addWidget(self.nav)
        sb_lay.addStretch()

        btn_logout = QPushButton("  Cerrar sesion")
        btn_logout.setFixedHeight(46)
        btn_logout.setStyleSheet(f"""
            QPushButton {{
                background-color: {C['surface']};
                color: {C['text_muted']};
                border: none;
                border-top: 1px solid {C['border']};
                text-align: left;
                padding-left: 20px;
                font-size: 13px;
            }}
            QPushButton:hover {{ background-color: {C['rojo']}; color: white; }}
        """)
        btn_logout.clicked.connect(self._cerrar_sesion)
        sb_lay.addWidget(btn_logout)

        root.addWidget(sidebar_w)
        root.addWidget(self.stack, 1)

    def _crear_panel(self, key):
        paneles = {
            "ordenes":    PanelOrdenes,
            "menu":       PanelMenu,
            "usuarios":   PanelUsuarios,
            "reportes":   PanelReportes,
            "inventario": PanelInventario,
            "ia":         PanelIA,
        }
        return paneles.get(key, QWidget)()

    def _cerrar_sesion(self):
        r = QMessageBox.question(self, "Cerrar sesion", "Deseas cerrar sesion?",
                                 QMessageBox.Yes | QMessageBox.No)
        if r == QMessageBox.Yes:
            auth.logout()
            self.close()
            from ui.login import LoginDialog
            dlg = LoginDialog()
            if dlg.exec_() == dlg.Accepted:
                win = MainWindow()
                win.show()
                self._new_win = win