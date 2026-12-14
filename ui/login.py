import os, sys
from PyQt5.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel,
    QLineEdit, QPushButton, QMessageBox
)
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QFont, QPixmap, QIcon
import core.auth as auth
from ui.styles import C

def _assets_base():
    return sys._MEIPASS if getattr(sys, "frozen", False) else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class LoginDialog(QDialog):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("BoneStop POS — Iniciar sesión")
        _base = _assets_base()
        _ico  = os.path.join(_base, "assets", "logo.ico")
        if not os.path.exists(_ico):
            _ico = os.path.join(_base, "assets", "logo.png")
        if os.path.exists(_ico):
            self.setWindowIcon(QIcon(_ico))
        self.setFixedSize(380, 470)
        self.setWindowFlags(Qt.WindowCloseButtonHint)
        self.user = None
        self._build()

    def _build(self):
        lay = QVBoxLayout(self)
        lay.setSpacing(0)
        lay.setContentsMargins(0, 0, 0, 0)

        header = QLabel()
        header.setFixedHeight(172)
        header.setStyleSheet(f"background-color: {C['rojo']}; border-radius: 0;")
        h_lay = QVBoxLayout(header)
        h_lay.setContentsMargins(10, 8, 10, 8)
        h_lay.setSpacing(2)

        _base     = _assets_base()
        logo_path = os.path.join(_base, "assets", "logo_nobg.png")
        if not os.path.exists(logo_path):
            logo_path = os.path.join(_base, "assets", "logo.png")
        if os.path.exists(logo_path):
            lbl_logo = QLabel()
            px = QPixmap(logo_path).scaled(90, 90, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            lbl_logo.setPixmap(px)
            lbl_logo.setAlignment(Qt.AlignCenter)
            lbl_logo.setStyleSheet("background: transparent;")
            h_lay.addWidget(lbl_logo)

        lbl_brand = QLabel("BoneStop")
        lbl_brand.setFont(QFont("Arial Black", 16, QFont.Bold))
        lbl_brand.setStyleSheet("color: white; background: transparent; letter-spacing: 2px;")
        lbl_brand.setAlignment(Qt.AlignCenter)
        h_lay.addWidget(lbl_brand)

        sub = QLabel("Boneless & French Fries")
        sub.setStyleSheet("color: rgba(255,255,255,0.75); background: transparent; font-size: 11px;")
        sub.setAlignment(Qt.AlignCenter)
        h_lay.addWidget(sub)

        form = QVBoxLayout()
        form.setContentsMargins(40, 36, 40, 36)
        form.setSpacing(14)

        lbl_u = QLabel("Usuario")
        lbl_u.setStyleSheet(f"color: {C['text_muted']}; font-size: 11px; font-weight: bold; letter-spacing: 1px;")
        self.inp_user = QLineEdit()
        self.inp_user.setPlaceholderText("Ingresa tu usuario")
        self.inp_user.setFixedHeight(40)

        lbl_p = QLabel("Contraseña")
        lbl_p.setStyleSheet(f"color: {C['text_muted']}; font-size: 11px; font-weight: bold; letter-spacing: 1px;")
        self.inp_pass = QLineEdit()
        self.inp_pass.setEchoMode(QLineEdit.Password)
        self.inp_pass.setPlaceholderText("••••••••")
        self.inp_pass.setFixedHeight(40)
        self.inp_pass.returnPressed.connect(self._login)

        self.btn = QPushButton("INGRESAR")
        self.btn.setObjectName("btn_primary")
        self.btn.setFixedHeight(42)
        self.btn.setFont(QFont("Arial", 13, QFont.Bold))
        self.btn.clicked.connect(self._login)

        self.lbl_err = QLabel("")
        self.lbl_err.setStyleSheet(f"color: {C['rojo_light']}; font-size: 12px;")
        self.lbl_err.setAlignment(Qt.AlignCenter)

        form.addWidget(lbl_u)
        form.addWidget(self.inp_user)
        form.addWidget(lbl_p)
        form.addWidget(self.inp_pass)
        form.addSpacing(6)
        form.addWidget(self.btn)
        form.addWidget(self.lbl_err)
        form.addStretch()

        lay.addWidget(header)
        lay.addLayout(form)

    def _login(self):
        self.lbl_err.setText("")
        username = self.inp_user.text().strip()
        password = self.inp_pass.text()
        if not username or not password:
            self.lbl_err.setText("Completa todos los campos.")
            return
        try:
            self.user = auth.login(username, password)
            self.accept()
        except ValueError as e:
            self.lbl_err.setText(str(e))
            self.inp_pass.clear()
            self.inp_pass.setFocus()
