"""Diálogo de opciones de un platillo (incluye el cargo extra por papa).

El cargo extra (p. ej. gajo +$15) YA NO es un +$15 fijo hardcodeado
aqui: lo calcula ``core.models.calcular_cargo_extra_opciones`` con la
regla de BD (columna ``platillos.tiene_cargo_papa`` + tabla
``modificadores_precio``). Es la MISMA funcion que usa el re-precio al
guardar la orden, asi lo que se muestra en el carrito es lo que se
guarda. Si la BD aun no tiene la regla (tabla/columna anterior a la
migracion), el helper aplica el fallback historico documentado en
core/models.py.
"""

import logging

from PyQt5.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QVBoxLayout,
)

from core.logging_config import setup_logging
import core.models as m

setup_logging()
logger = logging.getLogger(__name__)


class DialogOpciones(QDialog):
    def __init__(self, parent, platillo, opciones):
        super().__init__(parent)
        self.setWindowTitle(f"Opciones: {platillo['nombre']}")
        self.setFixedWidth(360)
        self.seleccion = {}
        self._combos = {}
        self._platillo = platillo
        self.cargo_extra = 0.0
        lay = QVBoxLayout(self)
        form = QFormLayout()
        for op in opciones:
            cbo = QComboBox()
            for v in op["valores"].split(","):
                cbo.addItem(v.strip())
            self._combos[op["nombre"]] = cbo
            form.addRow(f"{op['nombre']}:", cbo)
        lay.addLayout(form)
        btns = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        btns.accepted.connect(self._aceptar)
        btns.rejected.connect(self.reject)
        lay.addWidget(btns)

    def _aceptar(self):
        self.seleccion = {k: v.currentText() for k, v in self._combos.items()}
        # Cargo extra por tipo de papa: regla en BD, misma funcion que el
        # re-precio al guardar la orden (ver core.models).
        self.cargo_extra = float(
            m.calcular_cargo_extra_opciones(self._platillo, self.seleccion)
        )
        self.accept()
