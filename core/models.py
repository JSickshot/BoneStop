"""Modelos de BoneStop POS (capa de datos / reglas de negocio).

Reglas que se cumplen aqui (no en la UI, ni en el bot, ni en el servidor):
- El precio de un platillo SIEMPRE se lee de ``platillos.precio`` en BD.
  Cualquier ``precio_unit`` que venga del cliente/bot se IGNORA.
- Dinero: los calculos de totales se hacen con ``Decimal``; la BD sigue
  guardando REAL por compatibilidad (ver schema.sql). La migracion a
  centavos enteros queda pendiente.
- Stock: la fuente de verdad son ``ingredientes`` + ``recetas``. La tabla
  ``inventario`` esta deprecada (ver abajo) y no se usa para stock.
- Los cambios de estado siguen la maquina de estados
  ``TRANSICIONES_PERMITIDAS`` y son atomicos: estado + historial +
  descuento de stock ocurren en UNA sola transaccion.
- Menu: la UNICA fuente en ejecucion es la BD (ver
  :func:`get_menu_por_categoria`); el seed de ``schema.sql`` y la lista
  ``PLATILLOS`` de ``main.py`` solo siembran datos iniciales.
- Recargos por opcion (p. ej. papa gajo +$15): viven en la tabla
  ``modificadores_precio`` y se suman en :func:`_resolver_precios_items`
  (ver :func:`calcular_cargo_extra_opciones`). La UI muestra el mismo
  cargo que se guarda: ambos usan esa misma funcion.
"""
import json
import logging
import re
import sqlite3
from datetime import datetime
from decimal import Decimal, InvalidOperation

from core.db import DB, transaccion
from core.auth import current_user, hash_password

_log = logging.getLogger(__name__)

# --- Maquina de estados de ordenes -----------------------------------------
ESTADOS_VALIDOS = {"pendiente", "en_preparacion", "lista", "pagada", "cancelada"}

TRANSICIONES_PERMITIDAS = {
    "pendiente": {"en_preparacion", "cancelada"},
    "en_preparacion": {"lista", "cancelada"},
    "lista": {"pagada", "cancelada"},
    "pagada": set(),
    "cancelada": set(),
}

METODOS_PAGO_VALIDOS = {"efectivo", "tarjeta", "transferencia"}

# Alias del nombre viejo del estado ('preparacion') que todavia pueden
# mandar la UI o plantillas viejas. Se normaliza en el borde del modelo.
_ESTADO_LEGACY = {"preparacion": "en_preparacion"}


def _normalizar_estado(estado) -> str:
    if estado is None:
        return estado
    return _ESTADO_LEGACY.get(str(estado), str(estado))


def _dinero(valor) -> Decimal:
    """Convierte un valor de BD/cliente a Decimal (via str, nunca float)."""
    try:
        return Decimal(str(valor))
    except (InvalidOperation, TypeError, ValueError):
        raise ValueError(f"Valor monetario no valido: {valor!r}")


def _a_float(valor: Decimal) -> float:
    """Decimal -> float redondeado a centavos, para guardar en la BD REAL."""
    return float(valor.quantize(Decimal("0.01")))


def _validar_cantidad(cantidad) -> int:
    """Cantidad entera >= 1. Acepta int o str numerico entero."""
    if isinstance(cantidad, bool):
        raise ValueError(f"Cantidad no valida: {cantidad!r}")
    if isinstance(cantidad, float):
        if not cantidad.is_integer():
            raise ValueError(f"Cantidad no valida: {cantidad!r}")
        cantidad = int(cantidad)
    try:
        cantidad = int(cantidad)
    except (TypeError, ValueError):
        raise ValueError(f"Cantidad no valida: {cantidad!r}")
    if cantidad < 1:
        raise ValueError(f"Cantidad debe ser >= 1, llego {cantidad}.")
    return cantidad


def get_usuarios(solo_activos=True) -> list:
    sql = "SELECT id, nombre, username, rol, activo, creado_en FROM usuarios"
    if solo_activos:
        sql += " WHERE activo = 1"
    sql += " ORDER BY nombre"
    return DB.fetchall(sql)


def crear_usuario(nombre, username, password, rol) -> int:
    hashed = hash_password(password)
    cur = DB.execute(
        "INSERT INTO usuarios (nombre, username, password, rol) VALUES (?, ?, ?, ?)",
        (nombre, username, hashed, rol),
        commit=True,
    )
    return cur.lastrowid


def actualizar_usuario(uid, nombre, rol, activo, password=None):
    if password:
        hashed = hash_password(password)
        DB.execute(
            "UPDATE usuarios SET nombre=?, rol=?, activo=?, password=? WHERE id=?",
            (nombre, rol, activo, hashed, uid), commit=True,
        )
    else:
        DB.execute(
            "UPDATE usuarios SET nombre=?, rol=?, activo=? WHERE id=?",
            (nombre, rol, activo, uid), commit=True,
        )


def eliminar_usuario(uid):
    DB.execute("UPDATE usuarios SET activo=0 WHERE id=?", (uid,), commit=True)

def get_categorias() -> list:
    return DB.fetchall("SELECT * FROM categorias ORDER BY nombre")


def crear_categoria(nombre) -> int:
    cur = DB.execute("INSERT INTO categorias (nombre) VALUES (?)", (nombre,), commit=True)
    return cur.lastrowid


def eliminar_categoria(cid):
    DB.execute("DELETE FROM categorias WHERE id=?", (cid,), commit=True)

def get_platillos(solo_activos=True) -> list:
    sql = """
        SELECT p.*, c.nombre AS categoria,
               (SELECT COUNT(*) FROM opciones_platillo op WHERE op.platillo_id = p.id) AS num_opciones
        FROM platillos p
        LEFT JOIN categorias c ON p.categoria_id = c.id
    """
    if solo_activos:
        sql += " WHERE p.activo = 1"
    sql += " ORDER BY c.nombre, p.nombre"
    return DB.fetchall(sql)


def get_platillo(pid) -> dict | None:
    return DB.fetchone("SELECT * FROM platillos WHERE id=?", (pid,))


def get_menu_por_categoria(solo_activos=True) -> dict:
    """Menu agrupado por categoria: {categoria: [platillo, ...]}.

    UNICA fuente del menu en ejecucion: la tabla ``platillos`` en BD
    (platillos activos, con su categoria). El seed de ``schema.sql`` y
    la lista ``PLATILLOS`` de ``main.py`` solo siembran datos iniciales;
    una vez creada la BD, el menu se edita en el panel de menu y se lee
    de aqui. Lo usan el bot, el servidor web y cualquier UI que agrupe
    por categoria, para no copiar el agrupado en cada sitio.
    """
    menu = {}
    for p in get_platillos(solo_activos=solo_activos):
        cat = p["categoria"] or "Sin categoría"
        menu.setdefault(cat, []).append(p)
    return menu


def get_opciones_platillo(pid) -> list:
    return DB.fetchall(
        "SELECT * FROM opciones_platillo WHERE platillo_id=?", (pid,)
    )


def crear_platillo(nombre, descripcion, precio, categoria_id) -> int:
    precio_dec = _dinero(precio)
    if precio_dec < 0:
        raise ValueError("El precio no puede ser negativo.")
    cur = DB.execute(
        "INSERT INTO platillos (nombre, descripcion, precio, categoria_id) VALUES (?,?,?,?)",
        (nombre, descripcion, _a_float(precio_dec), categoria_id or None),
        commit=True,
    )
    return cur.lastrowid


def actualizar_platillo(pid, nombre, descripcion, precio, categoria_id, activo):
    precio_dec = _dinero(precio)
    if precio_dec < 0:
        raise ValueError("El precio no puede ser negativo.")
    DB.execute(
        "UPDATE platillos SET nombre=?, descripcion=?, precio=?, categoria_id=?, activo=? WHERE id=?",
        (nombre, descripcion, _a_float(precio_dec), categoria_id or None, activo, pid),
        commit=True,
    )


def guardar_opciones_platillo(pid, opciones: list):
    DB.execute("DELETE FROM opciones_platillo WHERE platillo_id=?", (pid,))
    for op in opciones:
        DB.execute(
            "INSERT INTO opciones_platillo (platillo_id, nombre, valores) VALUES (?,?,?)",
            (pid, op["nombre"], op["valores"]),
        )
    DB.commit()


def eliminar_platillo(pid):
    DB.execute("UPDATE platillos SET activo=0 WHERE id=?", (pid,), commit=True)


def borrar_platillo_definitivo(pid):
    """
    Borra el platillo, sus opciones y su receta de forma permanente.
    Si existe un ingrediente con el mismo nombre que el platillo (creado automaticamente),
    tambien lo elimina del inventario.
    """
    # Obtener nombre del platillo antes de borrarlo
    platillo = DB.fetchone("SELECT nombre FROM platillos WHERE id=?", (pid,))

    # Borrar receta y obtener ingredientes vinculados para posible limpieza
    ingredientes_vinculados = DB.fetchall(
        "SELECT ingrediente_id FROM recetas WHERE platillo_id=?", (pid,)
    )
    DB.execute("DELETE FROM recetas           WHERE platillo_id=?", (pid,))
    DB.execute("DELETE FROM opciones_platillo WHERE platillo_id=?", (pid,))
    DB.execute("DELETE FROM platillos          WHERE id=?",         (pid,))

    # Si el ingrediente tiene el mismo nombre que el platillo, borrarlo del inventario
    # (fue creado automaticamente por auto_registrar_en_inventario)
    if platillo:
        for ing in ingredientes_vinculados:
            iid = ing["ingrediente_id"]
            ing_row = DB.fetchone(
                "SELECT id, nombre FROM ingredientes WHERE id=?", (iid,)
            )
            if ing_row and ing_row["nombre"].lower() == platillo["nombre"].lower():
                # Verificar que ningun otro platillo use este ingrediente
                otros = DB.fetchone(
                    "SELECT id FROM recetas WHERE ingrediente_id=?", (iid,)
                )
                if not otros:
                    DB.execute("DELETE FROM ingredientes WHERE id=?", (iid,))

    DB.commit()


def auto_registrar_en_inventario(platillo_id, nombre_platillo, cantidad_inicial=0, unidad="pza"):
    """
    Al crear un platillo nuevo, registra automaticamente un ingrediente con el
    mismo nombre en inventario y crea la receta (1 unidad por defecto).
    Si ya existe un ingrediente con ese nombre, solo vincula la receta si no existe.
    Si ya existe la receta, no hace nada.
    """
    # Buscar si ya existe ingrediente con ese nombre
    ing = DB.fetchone(
        "SELECT id FROM ingredientes WHERE nombre=?", (nombre_platillo,)
    )
    if not ing:
        # Crear ingrediente nuevo
        cur = DB.execute(
            "INSERT INTO ingredientes (nombre, cantidad, unidad, stock_minimo) VALUES (?,?,?,?)",
            (nombre_platillo, cantidad_inicial, unidad, 0),
        )
        ing_id = cur.lastrowid
    else:
        ing_id = ing["id"]

    # Vincular receta si no existe
    existe_receta = DB.fetchone(
        "SELECT id FROM recetas WHERE platillo_id=? AND ingrediente_id=?",
        (platillo_id, ing_id)
    )
    if not existe_receta:
        DB.execute(
            "INSERT INTO recetas (platillo_id, ingrediente_id, cantidad) VALUES (?,?,?)",
            (platillo_id, ing_id, 1),
        )
    DB.commit()
    return ing_id

def get_mesas() -> list:
    return DB.fetchall("SELECT * FROM mesas WHERE activa=1 ORDER BY nombre")


def crear_mesa(nombre) -> int:
    cur = DB.execute("INSERT INTO mesas (nombre) VALUES (?)", (nombre,), commit=True)
    return cur.lastrowid

def get_ordenes(estado=None, fecha=None, incluir_eliminadas=False) -> list:
    estado = _normalizar_estado(estado) if estado else None
    sql = """
        SELECT o.*, m.nombre AS mesa, u.nombre AS mesero
        FROM ordenes o
        LEFT JOIN mesas    m ON o.mesa_id   = m.id
        LEFT JOIN usuarios u ON o.mesero_id = u.id
        WHERE 1=1
    """
    params = []
    if not incluir_eliminadas:
        sql += " AND o.eliminada = 0"
    if estado:
        sql += " AND o.estado = ?"
        params.append(estado)
    if fecha:
        sql += " AND DATE(o.creada_en) = ?"
        params.append(fecha)
    sql += " ORDER BY o.creada_en DESC"
    return DB.fetchall(sql, params)


def get_orden(oid, incluir_eliminada=False) -> dict | None:
    sql = """
        SELECT o.*, m.nombre AS mesa, u.nombre AS mesero
        FROM ordenes o
        LEFT JOIN mesas    m ON o.mesa_id   = m.id
        LEFT JOIN usuarios u ON o.mesero_id = u.id
        WHERE o.id = ?
    """
    params = [oid]
    if not incluir_eliminada:
        sql += " AND o.eliminada = 0"
    return DB.fetchone(sql, params)


def get_items_orden(oid) -> list:
    return DB.fetchall("""
        SELECT oi.*, p.nombre AS platillo
        FROM orden_items oi
        JOIN platillos p ON oi.platillo_id = p.id
        WHERE oi.orden_id = ?
    """, (oid,))


# --- Recargos por opcion (cargo extra por papa, p. ej. gajo +$15) --------
# Antes el cargo vivia en dos sitios distintos y no coincidian: la UI
# (ui/dialogs/opciones.py) sumaba +$15 fijos cuando la opcion era gajo o
# waffle y solo para los platillos de una lista por nombre
# (ui/dialogs/base.py), pero _resolver_precios_items() ignoraba el
# precio_unit que venia del cliente y re-preciaba solo con
# platillos.precio, asi que el +$15 se mostraba en el carrito y se
# PERDIA al guardar la orden. Ahora la regla vive en BD y hay UNA sola
# funcion que la calcula (calcular_cargo_extra_opciones), usada por la
# UI y por el re-precio: lo que se muestra es lo que se guarda.

# Lista historica por nombre (la vieja PLATILLOS_CON_CARGO_PAPA de
# ui/dialogs/base.py). Solo es FALLBACK cuando la BD aun no tiene la
# columna platillos.tiene_cargo_papa (BD anterior a la migracion).
_PLATILLOS_CARGO_PAPA_LEGACY = {
    "clase 1", "clase 2", "clase 11", "clase especial",
    "personal box", "the box", "duo box",
    "bonestop burger", "bonacio burger",
}


def get_modificadores_precio(platillo_id) -> list:
    """Recargos por opcion de un platillo (tabla modificadores_precio).

    Cada fila es (platillo_id, nombre_opcion, valor_opcion, precio_extra),
    p. ej. (8, 'Papas', 'Gajo', 15.0) para la Clase 2. Devuelve [] si la
    tabla aun no existe (BD anterior a la migracion).
    """
    try:
        return DB.fetchall(
            "SELECT * FROM modificadores_precio WHERE platillo_id=? "
            "ORDER BY nombre_opcion, valor_opcion",
            (platillo_id,),
        )
    except sqlite3.OperationalError:
        return []


def _valor_opcion_normalizado(valor) -> str:
    """'Gajo +$15' -> 'gajo': quita el sufijo de precio y normaliza.

    Asi una fila con valor_opcion='Gajo' casa con la opcion elegida
    'Gajo +$15' (texto que trae el valor de la opcion en BD).
    """
    v = str(valor or "").strip().lower()
    v = re.sub(r"\s*\+\s*\$?\s*\d+(?:[.,]\d{1,2})?\s*$", "", v).strip()
    return v


def _precio_en_texto_opcion(valor) -> Decimal:
    """Extrae el '+$N' del texto de una opcion: 'Gajo +$15' -> 15.

    Es el precio que el admin escribio en el propio valor de la opcion,
    no un precio inventado. 0 si el texto no trae sufijo de precio.
    """
    m = re.search(r"\+\s*\$?\s*(\d+(?:[.,]\d{1,2})?)\s*$", str(valor or ""))
    if not m:
        return Decimal("0")
    return _dinero(m.group(1).replace(",", "."))


def _tiene_cargo_papa(platillo: dict) -> bool:
    """True si el platillo admite cargo extra por papa.

    Fuente: columna ``platillos.tiene_cargo_papa`` (ver core/migrations).
    Si el dict no trae el campo (o la columna no existe en una BD vieja),
    se consulta directo y, en ultimo caso, se usa la lista historica por
    nombre como fallback documentado.
    """
    if platillo.get("tiene_cargo_papa") is not None:
        return bool(platillo["tiene_cargo_papa"])
    try:
        row = DB.fetchone(
            "SELECT tiene_cargo_papa FROM platillos WHERE id=?",
            (platillo["id"],),
        )
    except sqlite3.OperationalError:
        row = None
    if row is not None and row.get("tiene_cargo_papa") is not None:
        return bool(row["tiene_cargo_papa"])
    return str(platillo.get("nombre", "")).lower() in _PLATILLOS_CARGO_PAPA_LEGACY


def calcular_cargo_extra_opciones(platillo: dict, opciones: dict) -> Decimal:
    """Cargo extra total (por unidad) por las opciones elegidas.

    Reglas, en orden:
    1. Si el platillo no admite cargo por papa (ver _tiene_cargo_papa),
       el cargo es 0.
    2. Por cada opcion elegida se busca una fila en modificadores_precio
       (platillo_id, nombre_opcion, valor_opcion normalizado) y se suma
       su precio_extra.
    3. Si no hay fila, se lee el sufijo '+$N' del propio texto de la
       opcion elegida ('Gajo +$15' -> 15).

    La usan la UI (ui/dialogs/opciones.py, para mostrarlo en el carrito)
    y _resolver_precios_items (para guardarlo en la orden), asi ambos
    coinciden. Si la BD no tiene la tabla ni la columna (BD anterior a
    la migracion), el paso 2 devuelve [] y el paso 3 sigue funcionando
    con el texto de la opcion.
    """
    if not opciones:
        return Decimal("0")
    if not _tiene_cargo_papa(platillo):
        return Decimal("0")
    modificadores = get_modificadores_precio(platillo["id"])
    total = Decimal("0")
    for nombre_op, valor in (opciones or {}).items():
        valor_norm = _valor_opcion_normalizado(valor)
        fila = next(
            (
                r for r in modificadores
                if str(r["nombre_opcion"]).lower() == str(nombre_op).lower()
                and _valor_opcion_normalizado(r["valor_opcion"]) == valor_norm
            ),
            None,
        )
        if fila is not None:
            total += _dinero(fila["precio_extra"])
        else:
            total += _precio_en_texto_opcion(valor)
    return total


def _resolver_precios_items(items: list) -> list:
    """Valida los items y resuelve el precio DESDE LA BD.

    El precio que venga del cliente/bot se IGNORA por completo: aqui solo
    se aceptan ``platillo_id`` y ``cantidad`` (mas ``opciones``/``notas``
    opcionales). Devuelve la lista normalizada con ``precio_unit`` Decimal.

    El ``precio_unit`` es ``platillos.precio`` MAS el cargo extra por las
    opciones elegidas (ver calcular_cargo_extra_opciones): p. ej. una
    Clase 2 con Papas=Gajo queda en 165 + 15. Antes ese recargo se
    ignoraba al re-preciar y se perdia al guardar la orden.
    """
    if not items:
        raise ValueError("La orden necesita al menos un item.")
    resueltos = []
    for item in items:
        if not isinstance(item, dict):
            raise ValueError(f"Item no valido: {item!r}")
        try:
            pid = int(item.get("platillo_id"))
        except (TypeError, ValueError):
            raise ValueError(f"platillo_id no valido: {item.get('platillo_id')!r}")
        cantidad = _validar_cantidad(item.get("cantidad"))
        plat = DB.fetchone(
            "SELECT id, nombre, precio, activo FROM platillos WHERE id=?", (pid,)
        )
        if not plat:
            raise ValueError(f"Platillo no encontrado (id={pid}).")
        if not plat["activo"]:
            raise ValueError(f"Platillo no disponible: {plat['nombre']}.")
        precio_unit = _dinero(plat["precio"]) + calcular_cargo_extra_opciones(
            plat, item.get("opciones", {}) or {}
        )
        resueltos.append({
            "platillo_id": pid,
            "cantidad": cantidad,
            "precio_unit": precio_unit,
            "opciones": item.get("opciones", {}) or {},
            "notas": item.get("notas", "") or "",
        })
    return resueltos


def crear_orden(mesa_id, items: list, notas="", user_id=None) -> int:
    """Crea una orden. El precio se lee de la BD, nunca del cliente.

    items = [{"platillo_id": 1, "cantidad": 2,
              "opciones": {"Salsa": "Roja"}, "notas": ""}, ...]
    (Si algun item trae "precio_unit", se ignora.)

    - Valida que cada platillo exista y este activo, y cantidad int >= 1.
    - Verifica el stock ANTES de crear: si falta, aborta sin crear nada.
    - El folio del dia se calcula dentro de la transaccion BEGIN IMMEDIATE
      (SELECT MAX(folio_dia) + 1); si hay colision de unicidad, reintenta
      una vez y si no, error claro.
    user_id: pasar explicitamente desde el servidor web / bot.
             Si es None, se usa current_user() de la sesion de escritorio.
    """
    if user_id is None:
        user = current_user()
        if not user:
            raise ValueError("No hay sesión activa.")
        user_id = user["id"]

    resueltos = _resolver_precios_items(items)
    faltantes = verificar_stock(resueltos)
    if faltantes:
        detalle = "; ".join(
            f"{f['nombre']}: necesita {f['necesario']} {f['unidad']}, "
            f"hay {f['disponible']}"
            for f in faltantes
        )
        raise ValueError(f"Stock insuficiente: {detalle}")

    total = sum(
        (it["cantidad"] * it["precio_unit"] for it in resueltos), Decimal("0")
    )
    hoy = datetime.today().strftime("%Y-%m-%d")

    ultimo_error = None
    for intento in (1, 2):
        try:
            with transaccion():
                row = DB.fetchone(
                    "SELECT COALESCE(MAX(folio_dia), 0) AS mx FROM ordenes "
                    "WHERE DATE(creada_en) = ?",
                    (hoy,),
                )
                folio_dia = (row["mx"] or 0) + 1
                cur = DB.execute(
                    "INSERT INTO ordenes (mesa_id, mesero_id, total, notas, folio_dia) "
                    "VALUES (?,?,?,?,?)",
                    (mesa_id or None, user_id, _a_float(total), notas, folio_dia),
                )
                oid = cur.lastrowid
                for item in resueltos:
                    DB.execute(
                        "INSERT INTO orden_items (orden_id, platillo_id, cantidad, precio_unit, opciones, notas) "
                        "VALUES (?,?,?,?,?,?)",
                        (
                            oid,
                            item["platillo_id"],
                            item["cantidad"],
                            _a_float(item["precio_unit"]),
                            json.dumps(item.get("opciones", {}), ensure_ascii=False),
                            item.get("notas", ""),
                        ),
                    )
                _registrar_historial(oid, user_id, None, "pendiente")
            return oid
        except sqlite3.IntegrityError as e:
            # Reintentar SOLO si es colision del indice unico de folio;
            # cualquier otro IntegrityError (p. ej. FK) se propaga tal cual.
            if "idx_ordenes_folio_unico" not in str(e) and "ordenes" not in str(e):
                raise
            ultimo_error = e
            _log.warning("crear_orden: colision de folio (intento %d): %s", intento, e)
            continue
    raise ValueError(
        "No se pudo asignar el folio del dia tras 2 intentos; "
        f"intenta de nuevo. ({ultimo_error})"
    )


def _orden_para_ticket(oid) -> dict | None:
    """Orden + items en el formato que espera core.impresora."""
    orden = get_orden(oid)
    if not orden:
        return None
    orden = dict(orden)
    orden["items"] = get_items_orden(oid)
    return orden


def _intentar_imprimir(oid, nuevo_estado, imprimir_cocina=True):
    """Intenta imprimir el ticket segun el nuevo estado.

    Se llama DESPUES de confirmar la transaccion: un fallo de impresora
    nunca debe revertir un cambio de estado ya guardado. Los errores se
    registran y se sigue.

    ``imprimir_cocina=False`` omite el ticket de cocina al pasar a
    'en_preparacion': lo usa la orden directa (web/server.py), que no
    pasa por cocina y va directo a cobro. El ticket de venta al pagar
    no se ve afectado por este flag.
    """
    try:
        from core.impresora import imprimir_ticket_cocina, imprimir_ticket_venta
    except ImportError as e:
        _log.warning("Impresora no disponible (core.impresora): %s", e)
        return
    try:
        orden = _orden_para_ticket(oid)
        if not orden:
            return
        if nuevo_estado == "pagada":
            ok = imprimir_ticket_venta(orden)
            _log.info("Ticket de venta orden #%s: %s", oid, "OK" if ok else "FALLO")
        elif nuevo_estado == "en_preparacion":
            if not imprimir_cocina:
                _log.info(
                    "Ticket de cocina omitido por flag (orden directa) #%s", oid
                )
                return
            ok = imprimir_ticket_cocina(orden)
            _log.info("Ticket de cocina orden #%s: %s", oid, "OK" if ok else "FALLO")
    except Exception:
        _log.exception("Error imprimiendo ticket de la orden #%s", oid)


def cambiar_estado_orden(oid, nuevo_estado, metodo_pago=None, user_id=None,
                         imprimir_cocina=True):
    """Cambia el estado de una orden segun TRANSICIONES_PERMITIDAS.

    Toda la operacion (cambio de estado + historial + descuento de stock
    al pasar a 'pagada') ocurre en UNA sola transaccion: si descontar el
    stock falla, se hace rollback completo y la orden NO queda pagada.

    Al confirmar, intenta imprimir el ticket de venta (a 'pagada') o de
    cocina (a 'en_preparacion'); si la impresora falla, solo se registra
    el error y se sigue. ``imprimir_cocina=False`` omite el ticket de
    cocina (orden directa: no pasa por cocina, va directo a cobro).
    """
    nuevo_estado = _normalizar_estado(nuevo_estado)
    if nuevo_estado not in ESTADOS_VALIDOS:
        raise ValueError(
            f"Estado no valido: {nuevo_estado!r}. "
            f"Estados validos: {sorted(ESTADOS_VALIDOS)}"
        )
    if metodo_pago is not None and metodo_pago not in METODOS_PAGO_VALIDOS:
        raise ValueError(
            f"Metodo de pago no valido: {metodo_pago!r}. "
            f"Validos: {sorted(METODOS_PAGO_VALIDOS)}"
        )

    if user_id is None:
        user = current_user()
        if not user:
            raise ValueError("No hay sesión activa.")
        user_id = user["id"]

    with transaccion():
        orden = get_orden(oid)
        if not orden:
            raise ValueError("Orden no encontrada.")
        estado_actual = _normalizar_estado(orden["estado"])

        if nuevo_estado not in TRANSICIONES_PERMITIDAS[estado_actual]:
            raise ValueError(
                f"Transicion no permitida: {estado_actual!r} -> {nuevo_estado!r}."
            )

        if nuevo_estado == "pagada":
            if not metodo_pago:
                raise ValueError("Para marcar pagada se requiere metodo_pago.")
            items_orden = DB.fetchall(
                "SELECT platillo_id, cantidad FROM orden_items WHERE orden_id=?",
                (oid,),
            )
            # Si el stock no alcanza, descontar_stock levanta ValueError y
            # la transaccion revierte TODO (la orden no queda pagada).
            descontar_stock([
                {"platillo_id": i["platillo_id"], "cantidad": i["cantidad"]}
                for i in items_orden
            ])

        params = [nuevo_estado]
        sql = "UPDATE ordenes SET estado=?, actualizada_en=datetime('now','localtime')"
        if metodo_pago:
            sql += ", metodo_pago=?"
            params.append(metodo_pago)
        sql += " WHERE id=?"
        params.append(oid)
        DB.execute(sql, params)
        _registrar_historial(oid, user_id, estado_actual, nuevo_estado)

    _intentar_imprimir(oid, nuevo_estado, imprimir_cocina=imprimir_cocina)


def _registrar_historial(oid, uid, estado_ant, estado_new):
    DB.execute(
        "INSERT INTO orden_historial (orden_id, usuario_id, estado_ant, estado_new) VALUES (?,?,?,?)",
        (oid, uid, estado_ant, estado_new),
    )

def reporte_ventas(fecha_inicio, fecha_fin, metodo_pago=None, usuario_id=None) -> dict:
    sql = """
        SELECT
            o.id, o.creada_en, o.total, o.metodo_pago,
            u.nombre AS mesero, m.nombre AS mesa
        FROM ordenes o
        LEFT JOIN usuarios u ON o.mesero_id = u.id
        LEFT JOIN mesas    m ON o.mesa_id   = m.id
        WHERE o.estado = 'pagada'
          AND o.eliminada = 0
          AND DATE(o.creada_en) BETWEEN ? AND ?
    """
    params = [fecha_inicio, fecha_fin]
    if metodo_pago:
        sql += " AND o.metodo_pago = ?"
        params.append(metodo_pago)
    if usuario_id:
        sql += " AND o.mesero_id = ?"
        params.append(usuario_id)
    sql += " ORDER BY o.creada_en"

    ordenes = DB.fetchall(sql, params)
    total_general = sum((_dinero(o["total"]) for o in ordenes), Decimal("0"))

    sql_items = """
        SELECT p.nombre, SUM(oi.cantidad) AS cantidad, SUM(oi.cantidad * oi.precio_unit) AS subtotal
        FROM orden_items oi
        JOIN ordenes o ON oi.orden_id = o.id
        JOIN platillos p ON oi.platillo_id = p.id
        WHERE o.estado = 'pagada'
          AND o.eliminada = 0
          AND DATE(o.creada_en) BETWEEN ? AND ?
        GROUP BY p.id, p.nombre
        ORDER BY subtotal DESC
    """
    platillos = DB.fetchall(sql_items, [fecha_inicio, fecha_fin])

    return {
        "ordenes":       ordenes,
        "total":         float(total_general),
        "num_ordenes":   len(ordenes),
        "por_platillo":  platillos,
    }


def corte_caja(fecha=None) -> dict:
    if not fecha:
        fecha = datetime.today().strftime("%Y-%m-%d")
    return reporte_ventas(fecha, fecha)

# --- Inventario (tabla deprecada) -------------------------------------------
# DEPRECADO: la tabla `inventario` NO es fuente de verdad de stock.
# El stock real vive en `ingredientes` + `recetas`. Estas funciones se
# conservan solo por compatibilidad con el panel viejo; el codigo nuevo
# no debe usarlas. La tabla y sus datos NO se borran.
def get_inventario() -> list:
    """DEPRECADO: usa get_ingredientes(). Ver nota del modulo."""
    return DB.fetchall("SELECT * FROM inventario ORDER BY producto")


def guardar_inventario_item(pid, cantidad, unidad, producto):
    """DEPRECADO: el stock se mueve en ingredientes, no aqui."""
    if pid:
        DB.execute(
            "UPDATE inventario SET producto=?, cantidad=?, unidad=? WHERE id=?",
            (producto, cantidad, unidad, pid), commit=True,
        )
    else:
        DB.execute(
            "INSERT INTO inventario (producto, cantidad, unidad) VALUES (?,?,?)",
            (producto, cantidad, unidad), commit=True,
        )


def eliminar_inventario_item(pid):
    """DEPRECADO: ver nota del modulo."""
    DB.execute("DELETE FROM inventario WHERE id=?", (pid,), commit=True)

def get_ingredientes() -> list:
    return DB.fetchall("SELECT * FROM ingredientes ORDER BY nombre")

def get_ingrediente(iid) -> dict:
    return DB.fetchone("SELECT * FROM ingredientes WHERE id=?", (iid,))

def guardar_ingrediente(iid, nombre, cantidad, unidad, stock_minimo):
    if iid:
        DB.execute(
            "UPDATE ingredientes SET nombre=?, cantidad=?, unidad=?, stock_minimo=?, actualizado_en=datetime('now','localtime') WHERE id=?",
            (nombre, cantidad, unidad, stock_minimo, iid), commit=True,
        )
    else:
        DB.execute(
            "INSERT INTO ingredientes (nombre, cantidad, unidad, stock_minimo) VALUES (?,?,?,?)",
            (nombre, cantidad, unidad, stock_minimo), commit=True,
        )

def eliminar_ingrediente(iid):
    DB.execute("DELETE FROM ingredientes WHERE id=?", (iid,), commit=True)

def get_ingredientes_con_alerta() -> list:
    return DB.fetchall(
        "SELECT * FROM ingredientes WHERE cantidad <= stock_minimo AND stock_minimo > 0 ORDER BY nombre"
    )

def get_receta(platillo_id) -> list:
    return DB.fetchall("""
        SELECT r.*, i.nombre AS ingrediente, i.unidad
        FROM recetas r
        JOIN ingredientes i ON r.ingrediente_id = i.id
        WHERE r.platillo_id = ?
    """, (platillo_id,))

def guardar_receta(platillo_id, ingredientes):
    DB.execute("DELETE FROM recetas WHERE platillo_id=?", (platillo_id,))
    for ing in ingredientes:
        DB.execute(
            "INSERT INTO recetas (platillo_id, ingrediente_id, cantidad) VALUES (?,?,?)",
            (platillo_id, ing["ingrediente_id"], ing["cantidad"]),
        )
    DB.commit()

def _necesario_por_ingrediente(items) -> tuple:
    """Agrega lo que consume cada item segun su receta.

    Devuelve (necesario, sin_receta): necesario es {ingrediente_id:
    {"nombre", "unidad", "cantidad": Decimal}} y sin_receta los nombres
    de platillos que no tienen receta configurada (no consumen stock).
    """
    necesario = {}
    sin_receta = []
    for item in items:
        cantidad = _validar_cantidad(item.get("cantidad"))
        receta = get_receta(item["platillo_id"])
        if not receta:
            plat = DB.fetchone(
                "SELECT nombre FROM platillos WHERE id=?", (item["platillo_id"],)
            )
            sin_receta.append(plat["nombre"] if plat else f"id:{item['platillo_id']}")
            continue
        for r in receta:
            iid = r["ingrediente_id"]
            entrada = necesario.setdefault(iid, {
                "nombre": r["ingrediente"], "unidad": r["unidad"],
                "cantidad": Decimal("0"),
            })
            entrada["cantidad"] += _dinero(r["cantidad"]) * cantidad
    return necesario, sin_receta


def verificar_stock(items) -> list:
    """Devuelve la lista de faltantes: cada uno es un dict con
    nombre, unidad, necesario (Decimal) y disponible (Decimal).

    Lista vacia = alcanza el stock. Un ingrediente que ya no existe en
    la tabla tambien cuenta como faltante (disponible 0).
    """
    necesario, _sin_receta = _necesario_por_ingrediente(items)
    faltantes = []
    for iid, data in necesario.items():
        ing = get_ingrediente(iid)
        disponible = _dinero(ing["cantidad"]) if ing else Decimal("0")
        if disponible < data["cantidad"]:
            faltantes.append({
                "nombre": data["nombre"],
                "unidad": data["unidad"],
                "necesario": data["cantidad"],
                "disponible": disponible,
            })
    return faltantes


def descontar_stock(items):
    """Descuenta del stock lo que consumen los items segun sus recetas.

    Primero verifica el stock: si NO alcanza, levanta ValueError con el
    ingrediente y las cantidades, y NO descuenta nada (nunca deja el
    stock en negativo con MAX(0, ...) silencioso). Si se llama dentro de
    una transaccion abierta (p. ej. cambiar_estado_orden a 'pagada'), el
    error revierte toda la operacion.
    """
    necesario, sin_receta = _necesario_por_ingrediente(items)
    if sin_receta:
        _log.warning(
            "Platillos SIN receta configurada (stock no descontado): %s",
            ", ".join(sin_receta),
        )
    if not necesario:
        _log.info("descontar_stock: ninguna receta configurada, inventario sin cambios")
        return
    with transaccion():
        faltantes = verificar_stock(items)
        if faltantes:
            detalle = "; ".join(
                f"{f['nombre']}: necesita {f['necesario']} {f['unidad']}, "
                f"hay {f['disponible']}"
                for f in faltantes
            )
            raise ValueError(f"Stock insuficiente: {detalle}")
        for iid, data in necesario.items():
            DB.execute(
                "UPDATE ingredientes SET cantidad = cantidad - ?, "
                "actualizado_en=datetime('now','localtime') WHERE id=?",
                (_a_float(data["cantidad"]), iid),
            )
    _log.info("Stock descontado para %d ingrediente(s)", len(necesario))


def devolver_stock(oid):
    """Devuelve al stock lo consumido por una orden.

    Ya NO se usa en cambiar_estado_orden: la maquina de estados no permite
    salir de 'pagada', asi que una orden pagada nunca se cancela. Se
    conserva por compatibilidad para una devolucion manual futura.
    """
    items = DB.fetchall(
        "SELECT platillo_id, cantidad FROM orden_items WHERE orden_id=?", (oid,)
    )
    if not items:
        return
    necesario, _ = _necesario_por_ingrediente(items)
    with transaccion():
        for iid, data in necesario.items():
            DB.execute(
                "UPDATE ingredientes SET cantidad = cantidad + ?, actualizado_en=datetime('now','localtime') WHERE id=?",
                (_a_float(data["cantidad"]), iid),
            )


def borrar_orden(oid, user_id=None):
    """Borrado LOGICO de una orden: marca eliminada=1 y lo registra en
    orden_historial como auditoria (estado_new='eliminada'). Los datos
    quedan en la BD y fuera de listados y reportes.

    El borrado fisico anterior se elimino: borrar datos sin rastro no
    dejaba forma de auditar que orden desaparecio ni por que.
    """
    if user_id is None:
        user = current_user()
        if not user:
            raise ValueError("No hay sesión activa.")
        user_id = user["id"]
    with transaccion():
        orden = get_orden(oid, incluir_eliminada=True)
        if not orden:
            raise ValueError("Orden no encontrada.")
        if orden.get("eliminada"):
            raise ValueError("La orden ya estaba eliminada.")
        DB.execute(
            "UPDATE ordenes SET eliminada=1, actualizada_en=datetime('now','localtime') WHERE id=?",
            (oid,),
        )
        _registrar_historial(oid, user_id, orden["estado"], "eliminada")


def borrar_orden_permanente(oid):
    """Alias por compatibilidad con la UI: ahora hace borrado LOGICO.

    Antes eliminaba la orden, sus items y su historial de la BD sin dejar
    rastro. Ese comportamiento se retiro a proposito (ver borrar_orden).
    """
    borrar_orden(oid)

def agregar_items_orden(oid, items, user_id=None) -> None:
    """Agrega items a una orden pendiente o en preparacion.

    El precio se lee de la BD (ver _resolver_precios_items) y se verifica
    el stock de los items nuevos antes de agregarlos.
    """
    orden = get_orden(oid)
    if not orden:
        raise ValueError("Orden no encontrada.")
    if _normalizar_estado(orden["estado"]) not in ("pendiente", "en_preparacion"):
        raise ValueError("Solo se pueden agregar items a ordenes pendientes o en preparacion.")

    if user_id is None:
        user = current_user()
        if not user:
            raise ValueError("No hay sesion activa.")
        user_id = user["id"]

    resueltos = _resolver_precios_items(items)
    faltantes = verificar_stock(resueltos)
    if faltantes:
        detalle = "; ".join(
            f"{f['nombre']}: necesita {f['necesario']} {f['unidad']}, "
            f"hay {f['disponible']}"
            for f in faltantes
        )
        raise ValueError(f"Stock insuficiente: {detalle}")

    extra_total = sum(
        (it["cantidad"] * it["precio_unit"] for it in resueltos), Decimal("0")
    )
    with transaccion():
        for item in resueltos:
            DB.execute(
                "INSERT INTO orden_items (orden_id, platillo_id, cantidad, precio_unit, opciones, notas) "
                "VALUES (?,?,?,?,?,?)",
                (
                    oid,
                    item["platillo_id"],
                    item["cantidad"],
                    _a_float(item["precio_unit"]),
                    json.dumps(item.get("opciones", {}), ensure_ascii=False),
                    item.get("notas", ""),
                ),
            )
        DB.execute(
            "UPDATE ordenes SET total = total + ?, actualizada_en = datetime('now','localtime') WHERE id = ?",
            (_a_float(extra_total), oid),
        )

def eliminar_item_orden(item_id, user_id=None) -> None:
    """Elimina un item de una orden y recalcula el total."""
    item = DB.fetchone("SELECT * FROM orden_items WHERE id=?", (item_id,))
    if not item:
        raise ValueError("Item no encontrado.")

    orden = get_orden(item["orden_id"])
    if not orden:
        raise ValueError("Orden no encontrada.")
    if _normalizar_estado(orden["estado"]) not in ("pendiente", "en_preparacion"):
        raise ValueError("Solo se pueden eliminar items de ordenes pendientes o en preparacion.")

    subtotal = _dinero(item["cantidad"]) * _dinero(item["precio_unit"])
    with transaccion():
        DB.execute("DELETE FROM orden_items WHERE id=?", (item_id,))
        DB.execute(
            "UPDATE ordenes SET total = MAX(0, total - ?), actualizada_en = datetime('now','localtime') WHERE id = ?",
            (_a_float(subtotal), item["orden_id"]),
        )


def editar_item_orden(item_id, cantidad, opciones=None, user_id=None) -> None:
    """Cambia la cantidad y/u opciones de un item existente."""
    item = DB.fetchone("SELECT * FROM orden_items WHERE id=?", (item_id,))
    if not item:
        raise ValueError("Item no encontrado.")

    orden = get_orden(item["orden_id"])
    if not orden:
        raise ValueError("Orden no encontrada.")
    if _normalizar_estado(orden["estado"]) not in ("pendiente", "en_preparacion"):
        raise ValueError("Solo se pueden editar items de ordenes pendientes o en preparacion.")

    # Cantidad 0 = eliminar el item (comportamiento historico de la UI).
    try:
        _cant_num = int(cantidad)
    except (TypeError, ValueError):
        _cant_num = None
    if _cant_num == 0:
        return eliminar_item_orden(item_id, user_id)
    cantidad = _validar_cantidad(cantidad)

    diff_subtotal = (_dinero(cantidad) - _dinero(item["cantidad"])) * _dinero(item["precio_unit"])
    ops_json = json.dumps(opciones, ensure_ascii=False) if opciones is not None else item["opciones"]

    with transaccion():
        DB.execute(
            "UPDATE orden_items SET cantidad=?, opciones=? WHERE id=?",
            (cantidad, ops_json, item_id),
        )
        DB.execute(
            "UPDATE ordenes SET total = total + ?, actualizada_en = datetime('now','localtime') WHERE id = ?",
            (_a_float(diff_subtotal), item["orden_id"]),
        )
