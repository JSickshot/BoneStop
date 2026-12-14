"""Configuracion comun de los tests de BoneStop POS.

- Pone la raiz del repo en sys.path para poder hacer `import core...`.
- Fuerza DB_PATH a un archivo temporal: los tests NUNCA tocan el
  boneless.db real (se fija aqui, antes de importar ningun modulo de
  core, porque core.config/core.db leen la variable al importar).
- Desactiva la impresora por defecto en este proceso (los tests de
  modelos no deben escribir tickets; test_impresora.py la reactiva
  por test con su propio fixture).
"""

import os
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

_TMPDIR = Path(tempfile.mkdtemp(prefix="bonestop_tests_"))

# Forzado (no setdefault): un DB_PATH heredado del entorno podria apuntar
# al boneless.db real y los tests lo borrarian al reiniciar la BD.
os.environ["DB_PATH"] = str(_TMPDIR / "boneless_test.db")
os.environ["PRINTER_ENABLED"] = "0"
os.environ["PRINTER_TICKETS_DIR"] = str(_TMPDIR / "tickets")
