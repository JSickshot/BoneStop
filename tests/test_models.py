"""Tests de core.models (reglas de negocio de ordenes/stock).

Usan una BD SQLite temporal y fresca en cada test (ver conftest.py):
nunca tocan el boneless.db real. Cubren:

- crear_orden re-precia desde la BD e ignora el precio del cliente.
- crear_orden rechaza cantidad 0 / negativa y platillo inexistente o
  inactivo.
- verificar_stock bloquea sin stock.
- cambiar_estado_orden: secuencia valida pendiente -> en_preparacion
  -> lista -> pagada, y rechaza pagada -> pendiente, pendiente ->
  lista y cancelada -> pagada.
- descontar_stock falla si no hay stock y no deja la orden pagada.
- folio_dia consecutivo sin duplicar (3 ordenes el mismo dia).
- borrado logico: la orden eliminada no aparece en get_ordenes.
"""

import pytest
from pathlib import Path

import core.models as m
from core.db import DB, DB_PATH, init_db


@pytest.fixture()
def bd_temporal(tmp_path, monkeypatch):
    """BD temporal fresca: borra el archivo, ejecuta schema+migraciones.

    Tambien deja la impresora desactivada en core.config (sus atributos
    se fijan al importar y test_impresora.py los puede haber dejado en
    dummy): al pagar una orden no debe escribirse ningun ticket.
    """
    import core.config as _config

    monkeypatch.setattr(_config, "PRINTER_ENABLED", False)
    monkeypatch.setattr(_config, "PRINTER_TICKETS_DIR", str(tmp_path / "tickets"))
    DB.close()
    db_path = DB_PATH
    for suf in ("", "-wal", "-shm", "-journal"):
        p = Path(str(db_path) + suf)
        if p.exists():
            p.unlink()
    init_db()
    yield
    DB.close()
    for suf in ("", "-wal", "-shm", "-journal"):
        p = Path(str(db_path) + suf)
        if p.exists():
            p.unlink()


@pytest.fixture()
def datos(bd_temporal):
    """Siembra minima: usuario, mesa, platillo con receta y stock.

    - Platillo "Boneless Test": $100, receta 100 gr de "Pollo Test",
      stock inicial 1000 gr (alcanza para 10 unidades).
    - Platillo "Bebida Test": $25, sin receta (no consume stock).
    - Platillo "Platillo Inactivo": dado de baja (activo=0).
    """
    uid = m.crear_usuario("Mesero Test", "mesero_test", "clave-test-1234", "mesero")
    mid = m.crear_mesa("Mesa Test 1")
    m.guardar_ingrediente(None, "Pollo Test", 1000, "gr", 0)
    ing = DB.fetchone(
        "SELECT id FROM ingredientes WHERE nombre=?", ("Pollo Test",)
    )
    iid = ing["id"]
    pid = m.crear_platillo("Boneless Test", "Platillo de prueba", 100.0, None)
    m.guardar_receta(pid, [{"ingrediente_id": iid, "cantidad": 100}])
    pid_bebida = m.crear_platillo("Bebida Test", "Sin receta", 25.0, None)
    pid_inactivo = m.crear_platillo("Platillo Inactivo", "Dado de baja", 50.0, None)
    m.eliminar_platillo(pid_inactivo)
    return {
        "user_id": uid,
        "mesa_id": mid,
        "ingrediente_id": iid,
        "platillo_id": pid,
        "platillo_bebida_id": pid_bebida,
        "platillo_inactivo_id": pid_inactivo,
    }


def _crear_orden(datos, cantidad=1, precio_unit_cliente=None, platillo_id=None):
    """Crea una orden de prueba (1 item). precio_unit_cliente simula el
    precio que mandaria un cliente/bot: el modelo debe ignorarlo."""
    item = {
        "platillo_id": platillo_id or datos["platillo_id"],
        "cantidad": cantidad,
    }
    if precio_unit_cliente is not None:
        item["precio_unit"] = precio_unit_cliente
    return m.crear_orden(
        datos["mesa_id"], [item], user_id=datos["user_id"]
    )


def _a_lista(datos, oid):
    """Lleva una orden pendiente hasta 'lista' por la via valida."""
    m.cambiar_estado_orden(oid, "en_preparacion", user_id=datos["user_id"])
    m.cambiar_estado_orden(oid, "lista", user_id=datos["user_id"])


# --- crear_orden: re-precio y validaciones -----------------------------------

def test_crear_orden_reprecia_desde_bd_ignorando_precio_cliente(datos):
    oid = _crear_orden(datos, cantidad=2, precio_unit_cliente=1.0)
    orden = m.get_orden(oid)
    assert orden["total"] == pytest.approx(200.0)
    items = m.get_items_orden(oid)
    assert len(items) == 1
    assert items[0]["precio_unit"] == pytest.approx(100.0)  # precio de BD, no 1.0
    assert items[0]["cantidad"] == 2
    assert orden["estado"] == "pendiente"


def test_crear_orden_rechaza_cantidad_cero(datos):
    with pytest.raises(ValueError, match="Cantidad"):
        _crear_orden(datos, cantidad=0)


def test_crear_orden_rechaza_cantidad_negativa(datos):
    with pytest.raises(ValueError, match="Cantidad"):
        _crear_orden(datos, cantidad=-1)


def test_crear_orden_rechaza_platillo_inexistente(datos):
    with pytest.raises(ValueError, match="Platillo no encontrado"):
        _crear_orden(datos, platillo_id=999999)


def test_crear_orden_rechaza_platillo_inactivo(datos):
    with pytest.raises(ValueError, match="no disponible"):
        _crear_orden(datos, platillo_id=datos["platillo_inactivo_id"])


def test_crear_orden_sin_items_rechazada(datos):
    with pytest.raises(ValueError):
        m.crear_orden(datos["mesa_id"], [], user_id=datos["user_id"])


# --- Stock -------------------------------------------------------------------

def test_verificar_stock_bloquea_sin_stock(datos):
    # 11 unidades necesitan 1100 gr de pollo; solo hay 1000 gr.
    faltantes = m.verificar_stock(
        [{"platillo_id": datos["platillo_id"], "cantidad": 11}]
    )
    assert len(faltantes) == 1
    assert faltantes[0]["nombre"] == "Pollo Test"
    assert faltantes[0]["necesario"] > faltantes[0]["disponible"]


def test_verificar_stock_ok_cuando_alcanza(datos):
    assert m.verificar_stock(
        [{"platillo_id": datos["platillo_id"], "cantidad": 10}]
    ) == []


def test_crear_orden_bloquea_sin_stock_y_no_crea_nada(datos):
    antes = len(m.get_ordenes())
    with pytest.raises(ValueError, match="Stock insuficiente"):
        _crear_orden(datos, cantidad=11)
    assert len(m.get_ordenes()) == antes


# --- Maquina de estados ------------------------------------------------------

def test_cambiar_estado_secuencia_valida_hasta_pagada(datos):
    oid = _crear_orden(datos)
    m.cambiar_estado_orden(oid, "en_preparacion", user_id=datos["user_id"])
    assert m.get_orden(oid)["estado"] == "en_preparacion"
    m.cambiar_estado_orden(oid, "lista", user_id=datos["user_id"])
    assert m.get_orden(oid)["estado"] == "lista"
    m.cambiar_estado_orden(
        oid, "pagada", metodo_pago="efectivo", user_id=datos["user_id"]
    )
    orden = m.get_orden(oid)
    assert orden["estado"] == "pagada"
    assert orden["metodo_pago"] == "efectivo"


def test_cambiar_estado_rechaza_pagada_a_pendiente(datos):
    oid = _crear_orden(datos)
    _a_lista(datos, oid)
    m.cambiar_estado_orden(
        oid, "pagada", metodo_pago="tarjeta", user_id=datos["user_id"]
    )
    with pytest.raises(ValueError, match="Transicion no permitida"):
        m.cambiar_estado_orden(oid, "pendiente", user_id=datos["user_id"])
    assert m.get_orden(oid)["estado"] == "pagada"


def test_cambiar_estado_rechaza_pendiente_a_lista(datos):
    # La via directa pendiente -> lista es invalida: hay que pasar por
    # en_preparacion (es lo que hacia el viejo boton "Cobro directo").
    oid = _crear_orden(datos)
    with pytest.raises(ValueError, match="Transicion no permitida"):
        m.cambiar_estado_orden(oid, "lista", user_id=datos["user_id"])
    assert m.get_orden(oid)["estado"] == "pendiente"


def test_cambiar_estado_rechaza_cancelada_a_pagada(datos):
    oid = _crear_orden(datos)
    m.cambiar_estado_orden(oid, "cancelada", user_id=datos["user_id"])
    with pytest.raises(ValueError, match="Transicion no permitida"):
        m.cambiar_estado_orden(
            oid, "pagada", metodo_pago="efectivo", user_id=datos["user_id"]
        )
    assert m.get_orden(oid)["estado"] == "cancelada"


def test_cambiar_estado_pagada_exige_metodo_pago(datos):
    oid = _crear_orden(datos)
    _a_lista(datos, oid)
    with pytest.raises(ValueError, match="metodo_pago"):
        m.cambiar_estado_orden(oid, "pagada", user_id=datos["user_id"])
    assert m.get_orden(oid)["estado"] == "lista"


def test_cambiar_estado_acepta_alias_legacy_preparacion(datos):
    # Compatibilidad: el alias viejo 'preparacion' se normaliza a
    # 'en_preparacion' en el borde del modelo.
    oid = _crear_orden(datos)
    m.cambiar_estado_orden(oid, "preparacion", user_id=datos["user_id"])
    assert m.get_orden(oid)["estado"] == "en_preparacion"


# --- Descuento de stock al pagar ---------------------------------------------

def test_descontar_stock_falla_sin_stock_y_no_deja_pagada(datos):
    oid = _crear_orden(datos, cantidad=2)  # necesita 200 gr; hay 1000 gr
    _a_lista(datos, oid)
    # Entre la creacion y el cobro se agota el pollo.
    m.guardar_ingrediente(datos["ingrediente_id"], "Pollo Test", 0, "gr", 0)
    with pytest.raises(ValueError, match="Stock insuficiente"):
        m.cambiar_estado_orden(
            oid, "pagada", metodo_pago="efectivo", user_id=datos["user_id"]
        )
    # La orden NO quedo pagada (rollback completo) y el stock no quedo
    # en negativo.
    assert m.get_orden(oid)["estado"] == "lista"
    ing = m.get_ingrediente(datos["ingrediente_id"])
    assert ing["cantidad"] == 0


def test_pagar_descuenta_stock(datos):
    oid = _crear_orden(datos, cantidad=2)  # 200 gr de pollo
    _a_lista(datos, oid)
    m.cambiar_estado_orden(
        oid, "pagada", metodo_pago="efectivo", user_id=datos["user_id"]
    )
    ing = m.get_ingrediente(datos["ingrediente_id"])
    assert ing["cantidad"] == pytest.approx(800.0)


# --- Folio del dia -----------------------------------------------------------

def test_folio_dia_consecutivo_sin_duplicar(datos):
    oids = [_crear_orden(datos) for _ in range(3)]
    folios = [m.get_orden(oid)["folio_dia"] for oid in oids]
    assert folios == [1, 2, 3]
    assert len(set(folios)) == 3


# --- Borrado logico ----------------------------------------------------------

def test_borrado_logico_excluye_de_get_ordenes(datos):
    oid = _crear_orden(datos)
    otra = _crear_orden(datos)
    m.borrar_orden(oid, user_id=datos["user_id"])
    ids = [o["id"] for o in m.get_ordenes()]
    assert oid not in ids
    assert otra in ids
    assert m.get_orden(oid) is None
    # El dato sigue en la BD (borrado logico, no fisico).
    borrada = m.get_orden(oid, incluir_eliminada=True)
    assert borrada is not None
    assert borrada["eliminada"] == 1
    ids_todas = [o["id"] for o in m.get_ordenes(incluir_eliminadas=True)]
    assert oid in ids_todas
