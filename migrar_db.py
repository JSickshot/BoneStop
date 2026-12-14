"""Script LEGACY de migracion de inventario (ingredientes/recetas).

!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!
AVISO: script legacy. NO CORRER SIN RESPALDO de boneless.db.
- Es idempotente: se puede correr varias veces sin duplicar datos
  (INSERT OR IGNORE / guardar_ingrediente por nombre existente).
- Ya NO recrea la tabla ordenes: el viejo ``INSERT INTO ordenes
  SELECT * FROM _ordenes_old`` rompia cuando cambiaba el numero de
  columnas y PERDIA folio_dia. La migracion de esquema vive ahora en
  core/migrations.py y la ejecuta core.db.init_db().
- La inicializacion de la BD la hace core.db.init_db() (schema.sql +
  migraciones). Este script solo carga ingredientes y recetas.
!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from core.db import init_db
import core.models as m

INGREDIENTES = [
    ("Pollo boneless",    "gr",  3000, 400),
    ("Alitas",            "pza", 48,   6  ),
    ("Papas",             "gr",  5000, 500),
    ("Coca Cola",         "pza", 24,   4  ),
    ("Pepsi",             "pza", 24,   4  ),
    ("Mirinda",           "pza", 12,   2  ),
    ("Fuze Tea",          "pza", 12,   2  ),
    ("Agua mineral",      "pza", 12,   2  ),
    ("Agua natural",      "pza", 12,   2  ),
    ("Naranjada Mineral", "pza", 6,    2  ),
    ("Limonada Mineral",  "pza", 6,    2  ),
    ("Aros de cebolla",   "pza", 60,   10 ),
    ("Dedos de queso",    "pza", 30,   5  ),
]

RECETAS = {
    "Clase 1":          [("Pollo boneless", 200), ("Papas", 100)],
    "Clase 2":          [("Pollo boneless", 180), ("Papas", 200)],
    "Clase 11":         [("Pollo boneless", 220), ("Papas", 200)],
    "Clase Especial":   [("Pollo boneless", 220), ("Papas", 250)],
    "Personal Box":     [("Pollo boneless", 140), ("Papas", 150), ("Aros de cebolla", 3), ("Dedos de queso", 1)],
    "Duo Box":          [("Pollo boneless", 320), ("Papas", 250), ("Aros de cebolla", 4), ("Dedos de queso", 2)],
    "The Box":          [("Pollo boneless", 600), ("Papas", 600), ("Aros de cebolla", 10),("Dedos de queso", 5)],
    "BoneStop Burger":  [("Pollo boneless", 150), ("Papas", 150)],
    "Bonacio Burger":   [("Pollo boneless", 150), ("Papas", 150), ("Aros de cebolla", 2)],
    "Alitas 6 pzas":    [("Alitas", 6),  ("Papas", 150)],
    "Alitas 12 pzas":   [("Alitas", 12), ("Papas", 200)],
    "Alitas 18 pzas":   [("Alitas", 18), ("Papas", 200)],
    "Alitas 24 pzas":   [("Alitas", 24), ("Papas", 200)],
    "Orden de papas fritas":    [("Papas", 200)],
    "Orden de papas gajo":      [("Papas", 200)],
    "Orden de aros de cebolla": [("Aros de cebolla", 10)],
    "Orden de dedos de queso":  [("Dedos de queso", 5)],
    "Especial Fries":           [("Papas", 250)],
    "BoneStop Mix":             [("Papas", 400), ("Dedos de queso", 3), ("Aros de cebolla", 6)],
    "Refresco":          [("Coca Cola",         1)],
    "Fuze Tea":          [("Fuze Tea",          1)],
    "Agua de sabor":     [("Mirinda",           1)],
    "Agua Mineral":      [("Agua mineral",      1)],
    "Agua natural":      [("Agua natural",      1)],
    "Naranjada Mineral": [("Naranjada Mineral", 1)],
    "Limonada Mineral":  [("Limonada Mineral",  1)],
}


def _conectar():
    """Inicializa la BD con el init_db unico (schema.sql + migraciones)."""
    init_db()


def diagnostico():
    _conectar()
    print("\n" + "=" * 60)
    print("  DIAGNOSTICO BoneStop — Inventario")
    print("=" * 60)

    ings = m.get_ingredientes()
    print(f"\nIngredientes en DB ({len(ings)}):")
    for i in ings:
        print(f"  ID {i['id']:2d} | {i['nombre']:<22} | stock:{i['cantidad']:>7} {i['unidad']}")

    platillos = m.get_platillos()
    print(f"\nPlatillos en DB ({len(platillos)}):")
    for p in platillos:
        receta = m.get_receta(p["id"])
        estado = f"{len(receta)} ingredientes" if receta else "SIN RECETA"
        print(f"  ID {p['id']:2d} | {p['nombre']:<35} | {estado}")

    print("\nRecetas detalladas:")
    from core.db import DB
    recetas = DB.fetchall("""
        SELECT p.nombre AS platillo, i.nombre AS ingrediente, r.cantidad, i.unidad
        FROM recetas r
        JOIN platillos p ON r.platillo_id = p.id
        JOIN ingredientes i ON r.ingrediente_id = i.id
        ORDER BY p.nombre
    """)
    platillo_actual = None
    for r in recetas:
        if r["platillo"] != platillo_actual:
            platillo_actual = r["platillo"]
            print(f"\n  {platillo_actual}")
        print(f"    -> {r['ingrediente']} x {r['cantidad']} {r['unidad']}")

    print("\n" + "=" * 60 + "\n")


def migrar():
    print("=" * 52)
    print("  BoneStop POS — Migracion de inventario (LEGACY)")
    print("  Haz respaldo de boneless.db antes de correrlo.")
    print("=" * 52)

    print("\n[1/3] Creando tablas nuevas.")
    _conectar()
    from core.db import DB
    conn = DB.connect()
    tablas = [r["name"] for r in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table'"
    ).fetchall()]
    for t in ("ingredientes", "recetas"):
        print(f"   Tabla '{t}': {'OK' if t in tablas else 'FALLO'}")

    print("\n[2/3] Cargando ingredientes...")
    existentes = {i["nombre"]: i for i in m.get_ingredientes()}
    for nombre, unidad, stock, minimo in INGREDIENTES:
        if nombre in existentes:
            existing = existentes[nombre]
            m.guardar_ingrediente(existing["id"], nombre, existing["cantidad"], unidad, minimo)
            print(f"   = Ya existe (stock intacto): {nombre}")
        else:
            m.guardar_ingrediente(None, nombre, stock, unidad, minimo)
            print(f"   + Creado: {nombre} ({stock} {unidad})")

    print("\n[3/3] Asignando recetas...")
    ing_map   = {i["nombre"].lower(): i["id"] for i in m.get_ingredientes()}
    platillos = {p["nombre"].lower(): p["id"] for p in DB.fetchall(
        "SELECT id, nombre FROM platillos")}
    ok = 0
    no_plat = 0

    for nombre_platillo, ingredientes in RECETAS.items():
        pid = platillos.get(nombre_platillo.lower())
        if not pid:
            for key, val in platillos.items():
                if nombre_platillo.lower() in key or key in nombre_platillo.lower():
                    pid = val
                    break
        if not pid:
            print(f"   ! Platillo no encontrado: '{nombre_platillo}'")
            no_plat += 1
            continue

        receta = []
        for nombre_ing, cantidad in ingredientes:
            iid = ing_map.get(nombre_ing.lower())
            if not iid:
                for key, val in ing_map.items():
                    if nombre_ing.lower() in key or key in nombre_ing.lower():
                        iid = val
                        break
            if iid:
                receta.append({"ingrediente_id": iid, "cantidad": cantidad})
            else:
                print(f"     ! Ingrediente no encontrado: '{nombre_ing}'")
        if receta:
            m.guardar_receta(pid, receta)
            print(f"   + Receta: {nombre_platillo} ({len(receta)} ingredientes)")
            ok += 1

    print(f"\n   {ok} recetas configuradas.")
    if no_plat:
        print(f"   {no_plat} platillos no encontrados (corre cargar_menu.py primero).")

    print("\n" + "=" * 52)
    print("  Migracion completada.")
    print("  Usa --diagnostico para verificar el resultado.")
    print("=" * 52 + "\n")


def migrar_cancelada():
    """Compatibilidad: antes recreaba la tabla ordenes con
    ``INSERT INTO ordenes SELECT * FROM _ordenes_old`` (se rompia con
    distinto numero de columnas y perdia folio_dia).

    Ahora delega en core.migrations.aplicar_migraciones, que preserva
    folio_dia y reconstruye la tabla con lista explicita de columnas.
    Idempotente.
    """
    print("Delegando en core.migrations.aplicar_migraciones (preserva folio_dia)...")
    init_db()
    print("Migracion completada OK")


if __name__ == "__main__":
    if "--diagnostico" in sys.argv:
        diagnostico()
    else:
        migrar()
