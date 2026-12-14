"""Tests de core.config y del .env.example.

- La config carga sin archivo .env (los secretos quedan vacios).
- get_flask_secret_key() nunca devuelve el placeholder del .env.example
  ni un valor fijo hardcodeado: sin FLASK_SECRET_KEY genera una clave
  aleatoria por proceso (64 caracteres hex), estable dentro del proceso
  y distinta entre procesos; con la variable definida, la respeta.
- .env.example existe y solo trae placeholders, ningun valor real.

Las comprobaciones dependientes del entorno se hacen en subprocesos
frescos (python -c) con cwd temporal sin .env, para que el estado del
modulo importado en este proceso no contamine el resultado.
"""

import os
import re
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
ENV_EXAMPLE = RAIZ / ".env.example"

PLACEHOLDER_FLASK = "CAMBIAR_POR_UNA_CLAVE_ALEATORIA_LARGA"
PLACEHOLDER_TELEGRAM = "CAMBIAR_POR_TU_TOKEN"
PLACEHOLDER_GROQ = "CAMBIAR_POR_TU_CLAVE_GROQ"


def _env_limpio(extra=None):
    """Entorno sin secretos y con PYTHONPATH a la raiz del repo."""
    env = {
        k: v
        for k, v in os.environ.items()
        if k not in ("FLASK_SECRET_KEY", "TELEGRAM_BOT_TOKEN", "GROQ_API_KEY")
    }
    env["PYTHONPATH"] = str(RAIZ)
    if extra:
        env.update(extra)
    return env


def _corre_en_subproceso(codigo, cwd, extra_env=None):
    r = subprocess.run(
        [sys.executable, "-c", codigo],
        env=_env_limpio(extra_env),
        cwd=str(cwd),
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert r.returncode == 0, f"subproceso fallo: {r.stdout}\n{r.stderr}"
    return r.stdout.strip()


def test_env_example_existe_y_solo_trae_placeholders():
    assert ENV_EXAMPLE.is_file()
    texto = ENV_EXAMPLE.read_text(encoding="utf-8")
    assert PLACEHOLDER_FLASK in texto
    assert PLACEHOLDER_TELEGRAM in texto
    assert PLACEHOLDER_GROQ in texto
    # Ningun valor con pinta de secreto real: 64 hex (token_hex(32)) o
    # tokens de Telegram (digits:base64) o claves de API largas.
    assert not re.search(r"\b[0-9a-f]{64}\b", texto)
    assert not re.search(r"\b\d{6,}:[A-Za-z0-9_-]{20,}\b", texto)
    assert not re.search(r"(?i)\b(sk-[A-Za-z0-9]{10,}|gsk_[A-Za-z0-9]{10,})\b", texto)


def test_config_carga_sin_env(tmp_path):
    out = _corre_en_subproceso(
        "import core.config as c; "
        "print(repr(c.FLASK_SECRET_KEY), repr(c.TELEGRAM_BOT_TOKEN), "
        "repr(c.GROQ_API_KEY), c.FLASK_PORT)",
        cwd=tmp_path,
    )
    assert out == "None '' '' 5000"


def test_get_flask_secret_key_no_es_placeholder_ni_fija(tmp_path):
    out = _corre_en_subproceso(
        "from core.config import get_flask_secret_key as f; "
        "k1 = f(); k2 = f(); "
        "print(k1); print(k1 == k2)",
        cwd=tmp_path,
    )
    clave, estable = out.splitlines()
    assert clave != PLACEHOLDER_FLASK
    assert re.fullmatch(r"[0-9a-f]{64}", clave), "debe ser token_hex(32)"
    assert estable == "True"  # estable dentro del mismo proceso


def test_get_flask_secret_key_distinta_entre_procesos(tmp_path):
    codigo = "from core.config import get_flask_secret_key; print(get_flask_secret_key())"
    k1 = _corre_en_subproceso(codigo, cwd=tmp_path)
    k2 = _corre_en_subproceso(codigo, cwd=tmp_path)
    assert k1 != k2


def test_get_flask_secret_key_respeta_variable_de_entorno(tmp_path):
    # Valor obviamente de prueba, no un secreto real.
    out = _corre_en_subproceso(
        "from core.config import get_flask_secret_key; print(get_flask_secret_key())",
        cwd=tmp_path,
        extra_env={"FLASK_SECRET_KEY": "clave-de-prueba-solo-para-test"},
    )
    assert out == "clave-de-prueba-solo-para-test"
