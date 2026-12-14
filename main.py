import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from PyQt5.QtWidgets import (
    QApplication, QDialog, QLabel, QLineEdit, QMessageBox,
    QPushButton, QVBoxLayout,
)
from PyQt5.QtGui import QFont, QIcon
from ui.styles import QSS_GLOBAL

SALSAS   = 'BBQ,BBQ Spicy,Buffalo,Mango Habanero,Pelon Pelo Rico,Salsa de la Casa'
ADEREZOS = 'Ranch,Chipotle'

CATEGORIAS = ['Entradas', 'Boneless', 'Alitas', 'Combos', 'Extras', 'Bebidas']

PLATILLOS = [
    # Entradas
    ('Orden de papas fritas',    'Papas fritas clasicas',                                                      65.0,  'Entradas',  [('Tipo', 'Fritas,Gajo')]),
    ('Orden de papas gajo',      'Papas gajo',                                                                 80.0,  'Entradas',  []),
    ('Orden de aros de cebolla', '10 piezas',                                                                  90.0,  'Entradas',  []),
    ('Orden de dedos de queso',  '5 piezas',                                                                  100.0,  'Entradas',  []),
    ('Especial Fries',           'Papas con queso cheddar, tocino y aderezo',                                 125.0,  'Entradas',  [('Tipo de papa', 'Fritas,Gajo')]),
    ('BoneStop Mix',             'Papas fritas, papas gajo, 3 dedos de queso, 6 aros, 2 aderezos',           230.0,  'Entradas',  []),
    # Boneless
    ('Clase 1',          '200gr pechuga, vegetal y aderezo',                                                  155.0,  'Boneless', [('Salsa', SALSAS), ('Aderezo', ADEREZOS)]),
    ('Clase 2',          '180gr pechuga, 200gr papas, vegetal y aderezo',                                     165.0,  'Boneless', [('Salsa', SALSAS), ('Aderezo', ADEREZOS), ('Papas', 'Fritas,Gajo +$15')]),
    ('Clase 11',         '220gr pechuga en chipotle, 200gr papas, vegetal y aderezo',                         175.0,  'Boneless', [('Salsa', SALSAS), ('Aderezo', ADEREZOS), ('Papas', 'Fritas,Gajo +$15')]),
    ('Clase Especial',   'Cama de papas con queso y tocino, 220gr pechuga, vegetal y aderezo',                215.0,  'Boneless', [('Salsa', SALSAS), ('Aderezo', ADEREZOS), ('Papas', 'Fritas,Gajo')]),
    # Alitas
    ('Alitas 6 pzas',   'Con papas y aderezo ranch. 1 salsa + 1 aderezo',                                    160.0,  'Alitas',   [('Salsa', SALSAS), ('Aderezo', ADEREZOS)]),
    ('Alitas 12 pzas',  'Con papas y aderezo ranch. 2 salsas + 2 aderezos',                                  240.0,  'Alitas',   [('Salsa 1', SALSAS), ('Salsa 2', SALSAS), ('Aderezo 1', ADEREZOS), ('Aderezo 2', ADEREZOS)]),
    ('Alitas 18 pzas',  'Con papas y aderezo ranch. 3 salsas + 3 aderezos',                                  320.0,  'Alitas',   [('Salsa 1', SALSAS), ('Salsa 2', SALSAS), ('Salsa 3', SALSAS), ('Aderezo 1', ADEREZOS), ('Aderezo 2', ADEREZOS), ('Aderezo 3', ADEREZOS)]),
    ('Alitas 24 pzas',  'Con papas y aderezo ranch. 4 salsas + 4 aderezos',                                  400.0,  'Alitas',   [('Salsa 1', SALSAS), ('Salsa 2', SALSAS), ('Salsa 3', SALSAS), ('Salsa 4', SALSAS), ('Aderezo 1', ADEREZOS), ('Aderezo 2', ADEREZOS), ('Aderezo 3', ADEREZOS), ('Aderezo 4', ADEREZOS)]),
    # Combos
    ('The Box',         '3x Clase 1, 600gr papas, 10 aros, 5 dedos de queso, 4 aderezos',                    620.0,  'Combos',   [('Salsa 1', SALSAS), ('Salsa 2', SALSAS), ('Salsa 3', SALSAS), ('Aderezo 1', ADEREZOS), ('Aderezo 2', ADEREZOS), ('Aderezo 3', ADEREZOS), ('Aderezo 4', ADEREZOS)]),
    ('Personal Box',    '140gr pollo, papas, 3 aros, 1 dedo de queso, vegetal y aderezo',                    190.0,  'Combos',   [('Salsa', SALSAS), ('Aderezo', ADEREZOS)]),
    ('Duo Box',         '320gr pollo, papas, 4 aros, 2 dedos de queso, 2 aderezos',                          350.0,  'Combos',   [('Salsa 1', SALSAS), ('Salsa 2', SALSAS), ('Aderezo 1', ADEREZOS), ('Aderezo 2', ADEREZOS)]),
    ('BoneStop Burger', 'Pechuga, ensalada de col, queso, chipotle, papas, salsa y aderezo',                  170.0,  'Combos',   [('Salsa', SALSAS), ('Aderezo', ADEREZOS), ('Papas', 'Fritas,Gajo +$15')]),
    ('Bonacio Burger',  'Pechuga en BBQ, aros, tocino, papas y aderezo',                                      180.0,  'Combos',   [('Aderezo', ADEREZOS), ('Papas', 'Fritas,Gajo +$15')]),
    # Extras
    ('Aderezo Ranch',   'Aderezo ranch extra',   20.0, 'Extras', []),
    ('Aderezo Chipotle','Aderezo chipotle extra', 20.0, 'Extras', []),
    ('Salsa extra',     'Salsa a elegir',         20.0, 'Extras', [('Salsa', SALSAS)]),
    ('Queso extra',     'Queso extra',            20.0, 'Extras', []),
    # Bebidas
    ('Refresco',          'Refresco',         35.0, 'Bebidas', [('Tipo', 'Coca Cola,Pepsi,Mirinda')]),
    ('Fuze Tea',          'Fuze Tea',         35.0, 'Bebidas', []),
    ('Agua de sabor',     'Agua de sabor',    35.0, 'Bebidas', []),
    ('Agua Mineral',      'Agua mineral',     25.0, 'Bebidas', []),
    ('Agua natural',      'Agua natural',     25.0, 'Bebidas', []),
    ('Naranjada Mineral', 'Naranjada mineral',45.0, 'Bebidas', []),
    ('Limonada Mineral',  'Limonada mineral', 45.0, 'Bebidas', []),
] 

INGREDIENTES = [
    
    ('Pollo boneless',    'gr',  3000, 400),
    ('Alitas',            'pza', 48,   6  ),
    ('Papas',             'gr',  5000, 500),
    ('Coca Cola',         'pza', 24,   4  ),
    ('Pepsi',             'pza', 24,   4  ),
    ('Mirinda',           'pza', 12,   2  ),
    ('Fuze Tea',          'pza', 12,   2  ),
    ('Agua mineral',      'pza', 12,   2  ),
    ('Agua natural',      'pza', 12,   2  ),
    ('Naranjada Mineral', 'pza', 6,    2  ),
    ('Limonada Mineral',  'pza', 6,    2  ),
    ('Aros de cebolla',   'pza', 60,   10 ),
    ('Dedos de queso',    'pza', 30,   5  ),
]

RECETAS = {
    'Orden de papas fritas':    [('Papas', 200)],
    'Orden de papas gajo':      [('Papas', 200)],
    'Orden de aros de cebolla': [('Aros de cebolla', 10)],
    'Orden de dedos de queso':  [('Dedos de queso', 5)],
    'Especial Fries':           [('Papas', 250)],
    'BoneStop Mix':             [('Papas', 400), ('Dedos de queso', 3), ('Aros de cebolla', 6)],
    'Clase 1':                  [('Pollo boneless', 200), ('Papas', 100)],
    'Clase 2':                  [('Pollo boneless', 180), ('Papas', 200)],
    'Clase 11':                 [('Pollo boneless', 220), ('Papas', 200)],
    'Clase Especial':           [('Pollo boneless', 220), ('Papas', 250)],
    'Alitas 6 pzas':            [('Alitas', 6),  ('Papas', 150)],
    'Alitas 12 pzas':           [('Alitas', 12), ('Papas', 200)],
    'Alitas 18 pzas':           [('Alitas', 18), ('Papas', 200)],
    'Alitas 24 pzas':           [('Alitas', 24), ('Papas', 200)],
    'The Box':                  [('Pollo boneless', 600), ('Papas', 600), ('Aros de cebolla', 10), ('Dedos de queso', 5)],
    'Personal Box':             [('Pollo boneless', 140), ('Papas', 150), ('Aros de cebolla', 3),  ('Dedos de queso', 1)],
    'Duo Box':                  [('Pollo boneless', 320), ('Papas', 250), ('Aros de cebolla', 4),  ('Dedos de queso', 2)],
    'BoneStop Burger':          [('Pollo boneless', 150), ('Papas', 150)],
    'Bonacio Burger':           [('Pollo boneless', 150), ('Papas', 150), ('Aros de cebolla', 2)],
    'Refresco':                 [('Coca Cola', 1)],
    'Fuze Tea':                 [('Fuze Tea', 1)],
    'Agua de sabor':            [('Mirinda', 1)],
    'Agua Mineral':             [('Agua mineral', 1)],
    'Agua natural':             [('Agua natural', 1)],
    'Naranjada Mineral':        [('Naranjada Mineral', 1)],
    'Limonada Mineral':         [('Limonada Mineral', 1)],
}

def _base_app():
    if getattr(sys, 'frozen', False):
        return sys._MEIPASS
    return os.path.dirname(os.path.abspath(__file__))

def init_db():
    """Inicializa la BD con el init_db UNICO de core.db.

    core.db.init_db() ejecuta schema.sql (tablas, indices y siembra de
    catalogo: mesas, categorias, platillos, ingredientes y recetas) y
    despues las migraciones idempotentes de core.migrations (folio_dia,
    eliminada, debe_cambiar_password, normalizacion de estados, etc.).

    Aqui ya NO se ejecuta el schema a mano, NO hay ALTER TABLE
    improvisados ni backfill de folios: todo eso vive en core/.

    El admin inicial NO se siembra aqui: si la tabla de usuarios esta
    vacia, main() llama a core.auth.crear_admin_inicial(), que genera
    una contrasena temporal aleatoria con debe_cambiar_password=1 y la
    muestra una sola vez. No hay contrasena por defecto en el codigo.
    """
    from core.db import init_db as _init_db_core
    _init_db_core()

def _pedir_cambio_password_obligatorio(user):
    """Pide el cambio de contraseña obligatorio (escritorio).

    Se llama después del login cuando el usuario trae
    debe_cambiar_password=1 (por ejemplo, la contraseña temporal del
    primer arranque). No se puede saltar: si cierra el diálogo sin
    cambiarla, la app se cierra. Usa core.auth.cambiar_password(),
    que valida el mínimo de caracteres y quita la marca.
    """
    from core import auth as _auth

    while True:
        dlg = QDialog()
        dlg.setWindowTitle("Cambia tu contraseña")
        dlg.setFixedSize(360, 260)
        lay = QVBoxLayout(dlg)
        lay.addWidget(QLabel(
            "Por seguridad debes cambiar tu contraseña\n"
            "antes de entrar. Mínimo 8 caracteres."
        ))
        inp_nueva = QLineEdit()
        inp_nueva.setEchoMode(QLineEdit.Password)
        inp_nueva.setPlaceholderText("Nueva contraseña")
        inp_confirmar = QLineEdit()
        inp_confirmar.setEchoMode(QLineEdit.Password)
        inp_confirmar.setPlaceholderText("Confirma la nueva contraseña")
        btn = QPushButton("Guardar y entrar")
        btn.clicked.connect(dlg.accept)
        lay.addWidget(QLabel("Nueva contraseña"))
        lay.addWidget(inp_nueva)
        lay.addWidget(QLabel("Confirmar contraseña"))
        lay.addWidget(inp_confirmar)
        lay.addWidget(btn)

        if dlg.exec_() != QDialog.Accepted:
            sys.exit(0)

        nueva = inp_nueva.text()
        confirmar = inp_confirmar.text()
        if len(nueva) < 8:
            QMessageBox.warning(
                None, "Contraseña muy corta",
                "La contraseña debe tener al menos 8 caracteres.",
            )
            continue
        if nueva != confirmar:
            QMessageBox.warning(
                None, "No coinciden",
                "Las contraseñas no coinciden. Inténtalo de nuevo.",
            )
            continue
        try:
            _auth.cambiar_password(user["id"], nueva)
        except ValueError as e:
            QMessageBox.warning(None, "No se pudo cambiar", str(e))
            continue
        QMessageBox.information(
            None, "Listo", "Contraseña cambiada. Ya puedes entrar.",
        )
        return


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("BoneStop POS")
    app.setStyle("Fusion")
    app.setStyleSheet(QSS_GLOBAL)
    app.setFont(QFont("Segoe UI", 13))
    _base_ico = sys._MEIPASS if getattr(sys, "frozen", False) else os.path.dirname(os.path.abspath(__file__))
    _ico = os.path.join(_base_ico, "assets", "logo.ico")
    if not os.path.exists(_ico):
        _ico = os.path.join(_base_ico, "assets", "logo.png")
    if os.path.exists(_ico):
        app.setWindowIcon(QIcon(_ico))

    try:
        init_db()
    except Exception as e:
        QMessageBox.critical(None, "Error al inicializar", str(e))
        sys.exit(1)

    # Primer arranque sin usuarios: se crea el admin inicial con una
    # contrasena temporal aleatoria y se muestra UNA sola vez. No hay
    # contrasena por defecto en el codigo.
    from core import auth as _auth
    temp_password = _auth.crear_admin_inicial()
    if temp_password:
        QMessageBox.information(
            None,
            "Primer arranque — Contraseña temporal",
            "Se creó el usuario administrador inicial.\n\n"
            "Usuario: admin\n"
            f"Contraseña temporal: {temp_password}\n\n"
            "Anótala ahora: solo se muestra esta vez.\n"
            "Tendrás que cambiarla al entrar.",
        )

    from ui.login import LoginDialog
    from ui.main_window import MainWindow

    login = LoginDialog()
    if login.exec_() != login.Accepted:
        sys.exit(0)

    # Si entro con la contrasena temporal, debe cambiarla antes de entrar.
    if _auth.usuario_debe_cambiar_password(login.user):
        _pedir_cambio_password_obligatorio(login.user)

    window = MainWindow()
    window.show()
    sys.exit(app.exec_())

if __name__ == "__main__":
    main()