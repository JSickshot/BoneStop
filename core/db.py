"""Acceso a la base SQLite de BoneStop POS.

Reglas de este modulo:
- Una sola conexion singleton (``check_same_thread=False``) compartida por
  la app de escritorio, el servidor web y el bot.
- Un ``threading.RLock`` global protege TODA operacion contra la conexion.
- ``PRAGMA journal_mode=WAL``, ``foreign_keys=ON`` y ``busy_timeout=5000``.
- :func:`transaccion` es la unica forma de agrupar varias escrituras de
  forma atomica: hace ``BEGIN IMMEDIATE`` (serializa escritores, asi el
  folio del dia no puede duplicarse en carrera), commit al salir y
  rollback ante cualquier excepcion.
- :func:`init_db` es el UNICO inicializador: ejecuta ``schema.sql`` y
  despues las migraciones idempotentes de ``core.migrations``. main.py,
  web/server.py y el bot deben llamarlo a el, no reimplementarlo.

Compatibilidad: la clase ``DB`` conserva la API que ya usan los demas
modulos (``connect / execute / fetchall / fetchone / commit / rollback /
close``). Dentro de una transaccion activa, los ``commit=True`` y los
``DB.commit()`` sueltos se ignoran: solo el context manager decide
cuando se confirma o se revierte.
"""
import os
import sqlite3
import threading
from contextlib import contextmanager

from core.rutas import get_base_dir

# Ruta de la BD: UNA sola fuente, core.config.DB_PATH (que respeta la
# variable de entorno DB_PATH). Si core.config no esta disponible, se usa
# la logica local de antes (boneless.db en el directorio de datos).
try:
    from core.config import DB_PATH as _CONFIG_DB_PATH
except Exception:  # noqa: BLE001 - config no disponible: fallback local
    _CONFIG_DB_PATH = None

DB_PATH = _CONFIG_DB_PATH or os.path.join(get_base_dir(), "boneless.db")

_LOCK = threading.RLock()
# Profundidad de transaccion del hilo actual (0 = fuera de transaccion).
# Se usa threading.local porque el RLock es compartido pero la transaccion
# pertenece al hilo que la abrio.
_local = threading.local()


def _dict_factory(cursor, row):
    return {col[0]: row[i] for i, col in enumerate(cursor.description)}


def _en_transaccion() -> bool:
    return getattr(_local, "depth", 0) > 0


class DB:
    _conn: sqlite3.Connection | None = None

    @classmethod
    def connect(cls) -> sqlite3.Connection:
        with _LOCK:
            if cls._conn is None:
                cls._conn = sqlite3.connect(
                    DB_PATH, check_same_thread=False, timeout=30
                )
                cls._conn.row_factory = _dict_factory
                cls._conn.execute("PRAGMA journal_mode=WAL")
                cls._conn.execute("PRAGMA foreign_keys=ON")
                cls._conn.execute("PRAGMA busy_timeout=5000")
                cls._conn.execute("PRAGMA synchronous=NORMAL")
            return cls._conn

    @classmethod
    def execute(cls, sql: str, params=None, commit: bool = False):
        with _LOCK:
            conn = cls.connect()
            sql = sql.replace("%s", "?")
            cur = conn.execute(sql, params or ())
            # Dentro de una transaccion el commit lo decide el context
            # manager; un commit suelto aqui partiria la atomicidad.
            if commit and not _en_transaccion():
                conn.commit()
            return cur

    @classmethod
    def fetchall(cls, sql: str, params=None) -> list:
        with _LOCK:
            return cls.execute(sql, params).fetchall()

    @classmethod
    def fetchone(cls, sql: str, params=None) -> dict | None:
        with _LOCK:
            return cls.execute(sql, params).fetchone()

    @classmethod
    def commit(cls):
        with _LOCK:
            if cls._conn and not _en_transaccion():
                cls._conn.commit()

    @classmethod
    def rollback(cls):
        with _LOCK:
            if cls._conn and not _en_transaccion():
                cls._conn.rollback()

    @classmethod
    def close(cls):
        with _LOCK:
            if cls._conn:
                cls._conn.close()
                cls._conn = None


def get_connection() -> sqlite3.Connection:
    """Devuelve la conexion singleton (misma que ``DB.connect()``)."""
    return DB.connect()


@contextmanager
def transaccion():
    """Transaccion atomica con ``BEGIN IMMEDIATE``.

    Serializa a los escritores, por lo que dos hilos/procesos no pueden
    calcular el mismo folio del dia a la vez. Hace commit al salir sin
    error y rollback ante cualquier excepcion. Es reentrante: una
    transaccion anidada se suma a la exterior y solo la exterior confirma.
    """
    with _LOCK:
        conn = DB.connect()
        anidada = _en_transaccion()
        if not anidada:
            conn.execute("BEGIN IMMEDIATE")
        _local.depth = getattr(_local, "depth", 0) + 1
        try:
            yield conn
        except Exception:
            _local.depth -= 1
            if not anidada:
                conn.rollback()
            raise
        else:
            _local.depth -= 1
            if not anidada:
                conn.commit()


def init_db():
    """UNICO inicializador de la base de datos.

    1. Ejecuta ``schema.sql`` (fuente de verdad: crea tablas/indices y
       siembra catalogo, mesas, platillos, ingredientes y recetas con
       INSERT OR IGNORE, por lo que es idempotente).
    2. Aplica las migraciones idempotentes de ``core.migrations`` para
       bases viejas (columnas que falten, normalizacion de estados, etc.).

    Se puede llamar cuantas veces se quiera: la segunda vez no cambia nada.
    """
    import logging

    log = logging.getLogger(__name__)
    schema_path = os.path.join(get_base_dir(), "schema.sql")
    with _LOCK:
        conn = DB.connect()
        # Import perezoso: migrations importa DB, y db no debe importar
        # migrations en la cabecera (import circular).
        from core.migrations import aplicar_migraciones

        # 1. Migraciones ANTES del schema: en una BD vieja puede haber
        # varias ordenes con folio_dia=0 el mismo dia; si schema.sql
        # creara primero el indice unico idx_ordenes_folio_unico, fallaria
        # antes de que el backfill pudiera rellenar los folios.
        aplicar_migraciones(conn)
        # 2. schema.sql: fuente de verdad (tablas, indices, siembra).
        if os.path.exists(schema_path):
            with open(schema_path, "r", encoding="utf-8") as f:
                conn.executescript(f.read())
        else:
            log.warning("init_db: no se encontro schema.sql en %s", schema_path)
        # 3. Migraciones DESPUES del schema: cubre lo que el schema haya
        # creado nuevo (indices, columnas) en una BD fresca.
        aplicar_migraciones(conn)
        conn.commit()
