"""core/auth.py — Autenticacion y administracion de usuarios.

El usuario administrador inicial NO tiene una contrasena por defecto:
en el primer arranque sin usuarios se genera una contrasena temporal
aleatoria (ver crear_admin_inicial) que debe cambiarse en el primer
inicio de sesion (columna debe_cambiar_password).
"""
import logging
import secrets
import string

import bcrypt

from core.db import DB

log = logging.getLogger("bonestop.auth")

_session: dict | None = None

# Longitud de la contrasena temporal del admin inicial.
LONGITUD_PASSWORD_TEMPORAL = 12
# Longitud minima aceptada al cambiar contrasena.
LONGITUD_MINIMA_PASSWORD = 8


def login(username: str, password: str) -> dict:

    user = DB.fetchone(
        "SELECT * FROM usuarios WHERE username = %s AND activo = 1",
        (username,)
    )
    if not user:
        raise ValueError("Usuario no encontrado o inactivo.")

    if not bcrypt.checkpw(password.encode(), user["password"].encode()):
        raise ValueError("Contraseña incorrecta.")

    global _session
    _session = user
    return user


def logout():
    global _session
    _session = None


def current_user() -> dict | None:
    return _session


def require_role(*roles):
    user = current_user()
    if not user or user["rol"] not in roles:
        raise PermissionError("No tienes permiso para realizar esta acción.")


def hash_password(plain: str) -> str:
    return bcrypt.hashpw(plain.encode(), bcrypt.gensalt()).decode()


def ensure_debe_cambiar_password_column() -> bool:
    """Agrega la columna debe_cambiar_password a usuarios si no existe.

    Idempotente: si la columna ya existe no hace nada y devuelve False.
    Si la agrega, devuelve True. Si algo falla, registra el error y
    relanza la excepcion (nunca se ignora en silencio).
    """
    conn = DB.connect()
    columnas = [r["name"] for r in conn.execute("PRAGMA table_info(usuarios)")]
    if "debe_cambiar_password" in columnas:
        return False
    try:
        conn.execute(
            "ALTER TABLE usuarios "
            "ADD COLUMN debe_cambiar_password INTEGER NOT NULL DEFAULT 0"
        )
        conn.commit()
    except Exception:
        log.exception("No se pudo agregar la columna debe_cambiar_password")
        raise
    log.info("Columna debe_cambiar_password agregada a la tabla usuarios.")
    return True


def generar_password_temporal(longitud: int = LONGITUD_PASSWORD_TEMPORAL) -> str:
    """Genera una contrasena temporal aleatoria (letras y digitos)."""
    alfabeto = string.ascii_letters + string.digits
    return "".join(secrets.choice(alfabeto) for _ in range(longitud))


def crear_admin_inicial(username: str = "admin",
                        nombre: str = "Administrador") -> str | None:
    """Crea el admin inicial en primer arranque y devuelve su contrasena temporal.

    Solo actua si la tabla usuarios esta vacia; si ya hay usuarios devuelve
    None sin crear nada. La contrasena temporal se devuelve para mostrarla
    UNA sola vez al usuario; la funcion que la recibe no debe guardarla en
    ningun archivo ni log. El admin queda marcado con
    debe_cambiar_password=1 para obligar el cambio en su primer login.
    """
    ensure_debe_cambiar_password_column()
    total = DB.fetchone("SELECT COUNT(*) AS n FROM usuarios")
    if total and total["n"] > 0:
        return None

    temporal = generar_password_temporal()
    DB.execute(
        "INSERT INTO usuarios (nombre, username, password, rol, "
        "debe_cambiar_password) VALUES (?, ?, ?, ?, 1)",
        (nombre, username, hash_password(temporal), "admin"),
        commit=True,
    )
    log.info("Admin inicial '%s' creado con contrasena temporal.", username)
    return temporal


def usuario_debe_cambiar_password(user: dict | None) -> bool:
    """True si el usuario debe cambiar su contrasena en este login."""
    if not user:
        return False
    return bool(user.get("debe_cambiar_password"))


def cambiar_password(user_id: int, nueva_password: str) -> None:
    """Cambia la contrasena de un usuario y quita la marca de cambio obligado.

    La contrasena debe tener al menos LONGITUD_MINIMA_PASSWORD caracteres.
    """
    if not nueva_password or len(nueva_password) < LONGITUD_MINIMA_PASSWORD:
        raise ValueError(
            f"La contraseña debe tener al menos {LONGITUD_MINIMA_PASSWORD} caracteres."
        )
    cur = DB.execute(
        "UPDATE usuarios SET password = ?, debe_cambiar_password = 0 WHERE id = ?",
        (hash_password(nueva_password), user_id),
        commit=True,
    )
    if cur.rowcount == 0:
        raise ValueError("Usuario no encontrado.")
