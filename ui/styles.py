C = {
    "rojo":      "#C0392B",
    "rojo_dark": "#922B21",
    "rojo_light":"#F1948A",
    "bg":        "#1C1C1C",
    "surface":   "#2A2A2A",
    "surface2":  "#333333",
    "border":    "#444444",
    "text":      "#F0F0F0",
    "text_muted":"#888888",
    "green":     "#27AE60",
    "orange":    "#E67E22",
    "blue":      "#2980B9",
    "purple":    "#8E44AD",
    "white":     "#FFFFFF",
}

ROL_COLOR = {
    "admin":     C["rojo"],
    "superuser": C["purple"],
    "mesero":    C["orange"],
    "cocina":    C["green"],
    "caja":      C["blue"],
}

ESTADO_COLOR = {
    "pendiente":      "#E74C3C",
    # Estado canonico: 'en_preparacion'. 'preparacion' se conserva solo
    # como alias de compatibilidad (el modelo lo normaliza).
    "en_preparacion": "#E67E22",
    "preparacion":    "#E67E22",
    "lista":          "#27AE60",
    "pagada":         "#2980B9",
    "cancelada":      "#7F8C8D",
}

ESTADO_LABEL = {
    "pendiente":      "Pendiente",
    "en_preparacion": "En Preparación",
    "preparacion":    "En Preparación",
    "lista":          "Lista",
    "pagada":         "Pagada",
    "cancelada":      "Cancelada",
}

QSS_GLOBAL = f"""
QMainWindow, QDialog, QWidget {{
    background-color: {C['bg']};
    color: {C['text']};
    font-family: 'Segoe UI', Arial, sans-serif;
    font-size: 13px;
}}

/* ─── Botones base ─── */
QPushButton {{
    background-color: {C['surface2']};
    color: {C['text']};
    border: 1px solid {C['border']};
    border-radius: 6px;
    padding: 7px 18px;
    font-size: 13px;
}}
QPushButton:hover  {{ background-color: {C['rojo']}; border-color: {C['rojo']}; }}
QPushButton:pressed {{ background-color: {C['rojo_dark']}; }}
QPushButton:disabled {{ color: {C['text_muted']}; background-color: {C['surface']}; }}

QPushButton#btn_primary {{
    background-color: {C['rojo']};
    border-color: {C['rojo']};
    font-weight: bold;
}}
QPushButton#btn_primary:hover  {{ background-color: {C['rojo_dark']}; }}

QPushButton#btn_success {{
    background-color: {C['green']};
    border-color: {C['green']};
    color: white;
    font-weight: bold;
}}
QPushButton#btn_success:hover {{ background-color: #1E8449; }}

QPushButton#btn_danger {{
    background-color: #C0392B;
    border-color: #922B21;
    color: white;
}}
QPushButton#btn_danger:hover {{ background-color: #922B21; }}

/* ─── Inputs ─── */
QLineEdit, QTextEdit, QComboBox, QSpinBox, QDoubleSpinBox, QDateEdit {{
    background-color: {C['surface']};
    color: {C['text']};
    border: 1px solid {C['border']};
    border-radius: 5px;
    padding: 5px 8px;
    selection-background-color: {C['rojo']};
}}
QLineEdit:focus, QTextEdit:focus, QComboBox:focus,
QSpinBox:focus, QDoubleSpinBox:focus, QDateEdit:focus {{
    border-color: {C['rojo']};
}}
QComboBox::drop-down {{ border: none; }}
QComboBox QAbstractItemView {{
    background-color: {C['surface2']};
    color: {C['text']};
    selection-background-color: {C['rojo']};
}}

/* ─── Tablas ─── */
QTableWidget {{
    background-color: {C['surface']};
    color: {C['text']};
    gridline-color: {C['border']};
    border: 1px solid {C['border']};
    border-radius: 6px;
}}
QTableWidget::item {{ padding: 4px 8px; }}
QTableWidget::item:selected {{
    background-color: {C['rojo']};
    color: white;
}}
QHeaderView::section {{
    background-color: {C['surface2']};
    color: {C['text_muted']};
    border: none;
    border-bottom: 2px solid {C['rojo']};
    padding: 6px 10px;
    font-weight: bold;
    font-size: 12px;
}}

/* ─── Sidebar ─── */
QListWidget#sidebar {{
    background-color: {C['surface']};
    border: none;
    border-right: 2px solid {C['rojo']};
    font-size: 14px;
}}
QListWidget#sidebar::item {{
    padding: 14px 20px;
    color: {C['text_muted']};
}}
QListWidget#sidebar::item:selected {{
    background-color: {C['rojo']};
    color: white;
    border-left: 4px solid {C['rojo_dark']};
}}
QListWidget#sidebar::item:hover:!selected {{
    background-color: {C['surface2']};
    color: {C['text']};
}}

/* ─── Labels especiales ─── */
QLabel#titulo_seccion {{
    font-size: 20px;
    font-weight: bold;
    color: {C['white']};
}}
QLabel#subtitulo {{
    font-size: 12px;
    color: {C['text_muted']};
}}

/* ─── Scrollbar ─── */
QScrollBar:vertical {{
    background: {C['bg']};
    width: 8px;
    border-radius: 4px;
}}
QScrollBar::handle:vertical {{
    background: {C['border']};
    border-radius: 4px;
    min-height: 30px;
}}
QScrollBar::handle:vertical:hover {{ background: {C['rojo']}; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}

/* ─── Grupos ─── */
QGroupBox {{
    border: 1px solid {C['border']};
    border-radius: 8px;
    margin-top: 16px;
    padding-top: 8px;
    color: {C['text_muted']};
    font-size: 11px;
}}
QGroupBox::title {{
    subcontrol-origin: margin;
    left: 12px;
    padding: 0 6px;
}}

/* ─── Tabs ─── */
QTabWidget::pane {{ border: 1px solid {C['border']}; border-radius: 6px; }}
QTabBar::tab {{
    background: {C['surface']};
    color: {C['text_muted']};
    padding: 8px 18px;
    border-radius: 4px;
    margin-right: 4px;
}}
QTabBar::tab:selected {{ background: {C['rojo']}; color: white; }}

/* ─── MessageBox ─── */
QMessageBox {{ background-color: {C['surface']}; }}
QMessageBox QPushButton {{ min-width: 80px; }}
"""