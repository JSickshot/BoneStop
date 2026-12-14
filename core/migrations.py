"""Migraciones idempotentes de la base BoneStop POS.

Las ejecuta :func:`core.db.init_db` despues de ``schema.sql``. Cada
migracion comprueba primero si ya esta aplicada (``PRAGMA table_info``,
``sqlite_master``) y no hace nada si lo esta, por lo que se pueden correr
cuantas veces se quiera sin duplicar ni perder datos.

Reglas:
- Nunca se usa ``except: pass``: todo fallo se registra con logging y se
  propaga, para que un arranque no esconda una migracion rota.
- Nunca se recrea una tabla sin copiar sus datos con lista explicita de
  columnas (el viejo ``INSERT INTO ... SELECT *`` rompia al cambiar el
  numero de columnas).
- ``folio_dia`` se preserva siempre: si la tabla vieja no lo tiene se
  anade la columna y se rellenan los folios que falten por fecha.
"""
import logging
import sqlite3

log = logging.getLogger(__name__)

# Definicion canonica (debe coincidir con schema.sql) para reconstruir
# tablas cuyo CHECK quedo viejo. SQLite no permite ALTER CHECK.
ORDENES_COLUMNAS = [
    "id", "mesa_id", "mesero_id", "estado", "metodo_pago", "total",
    "notas", "folio_dia", "eliminada", "creada_en", "actualizada_en",
]
ORDENES_SQL_NUEVA = """CREATE TABLE ordenes_new (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    mesa_id        INTEGER REFERENCES mesas(id) ON DELETE SET NULL,
    mesero_id      INTEGER NOT NULL REFERENCES usuarios(id),
    estado         TEXT DEFAULT 'pendiente' CHECK(estado IN ('pendiente','en_preparacion','lista','pagada','cancelada')),
    metodo_pago    TEXT CHECK(metodo_pago IN ('efectivo','tarjeta','transferencia') OR metodo_pago IS NULL),
    total          REAL DEFAULT 0,
    notas          TEXT,
    folio_dia      INTEGER NOT NULL DEFAULT 0,
    eliminada      INTEGER NOT NULL DEFAULT 0,
    creada_en      TEXT DEFAULT (datetime('now','localtime')),
    actualizada_en TEXT DEFAULT (datetime('now','localtime'))
)"""

USUARIOS_COLUMNAS = [
    "id", "nombre", "username", "password", "rol", "activo",
    "debe_cambiar_password", "creado_en",
]
USUARIOS_SQL_NUEVA = """CREATE TABLE usuarios_new (
    id                    INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre                TEXT NOT NULL,
    username              TEXT NOT NULL UNIQUE,
    password              TEXT NOT NULL,
    rol                   TEXT NOT NULL CHECK(rol IN ('admin','superuser','mesero','cocina','caja')),
    activo                INTEGER DEFAULT 1,
    debe_cambiar_password INTEGER NOT NULL DEFAULT 0,
    creado_en             TEXT DEFAULT (datetime('now','localtime'))
)"""

# Platillos que admiten cargo extra por papa gajo/waffle. Antes era una
# lista por nombre en ui/dialogs/base.py (PLATILLOS_CON_CARGO_PAPA); ahora
# es la columna platillos.tiene_cargo_papa. Se marca por nombre para no
# depender de los ids. La lista se conserva aqui solo para la migracion
# que marca BD viejas.
PLATILLOS_CARGO_PAPA = [
    "clase 1", "clase 2", "clase 11", "clase especial",
    "personal box", "the box", "duo box",
    "bonestop burger", "bonacio burger",
]

# Recargos por opcion con precio CIERTO (fuente: seed de main.py, valores
# 'Gajo +$15'). Solo estos 4 platillos traian el recargo con precio en el
# seed; los demas con opcion 'Gajo' (Clase Especial, Especial Fries,
# Orden de papas fritas) NO traian precio, asi que NO se les inventa uno:
# si el admin escribe 'Gajo +$N' en el valor de la opcion, el cargo se lee
# de ese texto (ver _precio_en_texto_opcion en core/models.py).
# (nombre_platillo, nombre_opcion, valor_opcion, precio_extra)
MODIFICADORES_PRECIO_SEED = [
    ("Clase 2", "Papas", "Gajo", 15.0),
    ("Clase 11", "Papas", "Gajo", 15.0),
    ("BoneStop Burger", "Papas", "Gajo", 15.0),
    ("Bonacio Burger", "Papas", "Gajo", 15.0),
]

MODIFICADORES_PRECIO_SQL = """CREATE TABLE IF NOT EXISTS modificadores_precio (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    platillo_id   INTEGER NOT NULL REFERENCES platillos(id) ON DELETE CASCADE,
    nombre_opcion TEXT NOT NULL,
    valor_opcion  TEXT NOT NULL,
    precio_extra  REAL NOT NULL DEFAULT 0,
    UNIQUE(platillo_id, nombre_opcion, valor_opcion)
)"""


def _existe_tabla(conn, tabla: str) -> bool:
    row = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name=?",
        (tabla,),
    ).fetchone()
    return row is not None


def _columnas(conn, tabla: str) -> list:
    return [r["name"] for r in conn.execute(f"PRAGMA table_info({tabla})").fetchall()]


def _sql_tabla(conn, tabla: str) -> str:
    row = conn.execute(
        "SELECT sql FROM sqlite_master WHERE type='table' AND name=?",
        (tabla,),
    ).fetchone()
    return row["sql"] if row else ""


def _agregar_columna(conn, tabla: str, columna: str, definicion: str) -> bool:
    """Anade la columna si falta. Devuelve True si la creo."""
    if columna in _columnas(conn, tabla):
        return False
    conn.execute(f"ALTER TABLE {tabla} ADD COLUMN {columna} {definicion}")
    log.info("Migracion: columna %s.%s creada", tabla, columna)
    return True


def _reconstruir_tabla(conn, tabla: str, sql_nueva: str, columnas_nuevas: list,
                       transformaciones: dict | None = None):
    """Recrea una tabla con la definicion nueva preservando los datos.

    Copia solo la interseccion de columnas (lista explicita, nunca
    ``SELECT *``) para que no rompa si la vieja tiene mas o menos columnas.
    ``transformaciones`` permite reescribir una columna al copiar, p. ej.
    {"estado": "CASE WHEN estado='preparacion' THEN 'en_preparacion' ELSE estado END"}.
    """
    transformaciones = transformaciones or {}
    viejas = _columnas(conn, tabla)
    comunes = [c for c in columnas_nuevas if c in viejas]
    select_cols = ", ".join(
        transformaciones.get(c, c) for c in comunes
    )
    cols_sql = ", ".join(comunes)
    conn.execute("PRAGMA foreign_keys=OFF")
    try:
        conn.execute("BEGIN")
        conn.execute(sql_nueva)
        conn.execute(
            f"INSERT INTO {tabla}_new ({cols_sql}) "
            f"SELECT {select_cols} FROM {tabla}"
        )
        conn.execute(f"DROP TABLE {tabla}")
        conn.execute(f"ALTER TABLE {tabla}_new RENAME TO {tabla}")
        conn.execute("COMMIT")
    except Exception:
        try:
            conn.execute("ROLLBACK")
        except sqlite3.Error as e:
            log.error("Migracion %s: no se pudo revertir: %s", tabla, e)
        raise
    finally:
        conn.execute("PRAGMA foreign_keys=ON")
    log.info("Migracion: tabla %s reconstruida (CHECK actualizado)", tabla)


def _rellenar_folios_faltantes(conn):
    """Asigna folio_dia a las ordenes viejas que lo tienen en 0 o NULL.

    Por fecha, en orden de creacion, continuando desde el folio maximo
    ya existente ese dia. Preserva los folios que ya estaban bien.
    """
    filas = conn.execute(
        "SELECT id, DATE(creada_en) AS fecha FROM ordenes "
        "WHERE folio_dia IS NULL OR folio_dia = 0 ORDER BY creada_en ASC"
    ).fetchall()
    if not filas:
        return
    for f in filas:
        row = conn.execute(
            "SELECT COALESCE(MAX(folio_dia), 0) AS mx FROM ordenes "
            "WHERE DATE(creada_en) = ?",
            (f["fecha"],),
        ).fetchone()
        nuevo = (row["mx"] or 0) + 1
        conn.execute(
            "UPDATE ordenes SET folio_dia = ? WHERE id = ?", (nuevo, f["id"])
        )
    log.info("Migracion: %d folio(s) del dia rellenados", len(filas))


def _crear_indices(conn):
    if _existe_tabla(conn, "ordenes"):
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_ordenes_estado_fecha "
            "ON ordenes(estado, creada_en)"
        )
        # Unicidad del folio por dia (la fecha se deriva de creada_en).
        conn.execute(
            "CREATE UNIQUE INDEX IF NOT EXISTS idx_ordenes_folio_unico "
            "ON ordenes(DATE(creada_en), folio_dia)"
        )
    if _existe_tabla(conn, "orden_items"):
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_orden_items_orden "
            "ON orden_items(orden_id)"
        )


def _migrar_cargo_papa(conn):
    """Columna platillos.tiene_cargo_papa (regla del cargo por papa).

    Solo marca los platillos de la lista historica cuando la columna se
    acaba de crear: si ya existia, se respetan los valores que haya
    puesto el usuario y no se pisan.
    """
    if not _existe_tabla(conn, "platillos"):
        return
    creada = _agregar_columna(
        conn, "platillos", "tiene_cargo_papa", "INTEGER NOT NULL DEFAULT 0"
    )
    if creada:
        marcadores = ", ".join("?" for _ in PLATILLOS_CARGO_PAPA)
        conn.execute(
            f"UPDATE platillos SET tiene_cargo_papa = 1 "
            f"WHERE LOWER(nombre) IN ({marcadores})",
            PLATILLOS_CARGO_PAPA,
        )
        log.info("Migracion: tiene_cargo_papa marcado en platillos con cargo por papa")
    conn.commit()


def _migrar_modificadores_precio(conn):
    """Tabla modificadores_precio (recargos por opcion, p. ej. Gajo +$15).

    Idempotente: CREATE TABLE IF NOT EXISTS + INSERT OR IGNORE por la
    UNIQUE(platillo_id, nombre_opcion, valor_opcion). Se siembra por
    nombre de platillo (SELECT id FROM platillos WHERE nombre=?), no por
    id fijo, para que funcione aunque los ids del seed hayan cambiado.
    """
    if not _existe_tabla(conn, "platillos"):
        return
    conn.execute(MODIFICADORES_PRECIO_SQL)
    for nombre, opcion, valor, extra in MODIFICADORES_PRECIO_SEED:
        conn.execute(
            "INSERT OR IGNORE INTO modificadores_precio "
            "(platillo_id, nombre_opcion, valor_opcion, precio_extra) "
            "SELECT id, ?, ?, ? FROM platillos WHERE nombre = ?",
            (opcion, valor, extra, nombre),
        )
    conn.commit()


def aplicar_migraciones(conn):
    """Aplica todas las migraciones pendientes. Idempotente."""
    # --- ordenes ---------------------------------------------------------
    if _existe_tabla(conn, "ordenes"):
        _agregar_columna(conn, "ordenes", "folio_dia", "INTEGER NOT NULL DEFAULT 0")
        _agregar_columna(conn, "ordenes", "eliminada", "INTEGER NOT NULL DEFAULT 0")
        # Normalizar el nombre viejo del estado. Si el CHECK viejo lo
        # impide (rechaza 'en_preparacion'), se revierte y la
        # reconstruccion de abajo lo normaliza al copiar.
        try:
            conn.execute(
                "UPDATE ordenes SET estado = 'en_preparacion' WHERE estado = 'preparacion'"
            )
            conn.commit()
        except sqlite3.IntegrityError:
            conn.rollback()
            log.info("Migracion: CHECK viejo impide normalizar 'preparacion'; "
                     "se normalizara al reconstruir la tabla")
        _rellenar_folios_faltantes(conn)
        conn.commit()
        sql = _sql_tabla(conn, "ordenes")
        if "'en_preparacion'" not in sql:
            # CHECK viejo (con 'preparacion'): reconstruir la tabla.
            _reconstruir_tabla(
                conn, "ordenes", ORDENES_SQL_NUEVA, ORDENES_COLUMNAS,
                {"estado": "CASE WHEN estado='preparacion' "
                             "THEN 'en_preparacion' ELSE estado END"},
            )

    # --- usuarios --------------------------------------------------------
    if _existe_tabla(conn, "usuarios"):
        _agregar_columna(
            conn, "usuarios", "debe_cambiar_password", "INTEGER NOT NULL DEFAULT 0"
        )
        sql = _sql_tabla(conn, "usuarios")
        if "'superuser'" not in sql:
            _reconstruir_tabla(conn, "usuarios", USUARIOS_SQL_NUEVA, USUARIOS_COLUMNAS)

    # --- cargo extra por papa y recargos por opcion ----------------------
    _migrar_cargo_papa(conn)
    _migrar_modificadores_precio(conn)

    _crear_indices(conn)
    conn.commit()
    log.info("Migraciones aplicadas (idempotente, sin cambios si ya estaba al dia)")
