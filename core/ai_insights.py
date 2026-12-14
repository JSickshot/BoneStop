from core.db import DB
from core.logging_config import setup_logging
from collections import Counter, defaultdict
from datetime import datetime, timedelta
import json
import logging

setup_logging()
logger = logging.getLogger(__name__)
# Nota de privacidad: este módulo no registra contenido de mensajes ni datos
# personales; los logs llevan solo contadores (números de platillos, órdenes).

def recomendar_platillos(platillo_ids_en_carrito: list, top_n=3) -> list:

    if not platillo_ids_en_carrito:
        return _mas_vendidos_global(top_n)

    placeholders = ",".join("?" * len(platillo_ids_en_carrito))
    ordenes_rel = DB.fetchall(f"""
        SELECT DISTINCT orden_id FROM orden_items
        WHERE platillo_id IN ({placeholders})
    """, platillo_ids_en_carrito)

    if not ordenes_rel:
        return _mas_vendidos_global(top_n)

    orden_ids = [o["orden_id"] for o in ordenes_rel]
    placeholders2 = ",".join("?" * len(orden_ids))

    coocurrencias = DB.fetchall(f"""
        SELECT oi.platillo_id, p.nombre, p.precio, COUNT(*) as veces
        FROM orden_items oi
        JOIN platillos p ON oi.platillo_id = p.id
        WHERE oi.orden_id IN ({placeholders2})
          AND oi.platillo_id NOT IN ({placeholders})
          AND p.activo = 1
        GROUP BY oi.platillo_id
        ORDER BY veces DESC
        LIMIT ?
    """, orden_ids + platillo_ids_en_carrito + [top_n])

    return [
        {
            "platillo_id": r["platillo_id"],
            "nombre":      r["nombre"],
            "precio":      float(r["precio"]),
            "score":       r["veces"],
            "razon":       "Lo piden juntos frecuentemente",
        }
        for r in coocurrencias
    ]


def _mas_vendidos_global(top_n=3) -> list:
    rows = DB.fetchall("""
        SELECT oi.platillo_id, p.nombre, p.precio, SUM(oi.cantidad) as total
        FROM orden_items oi
        JOIN platillos p ON oi.platillo_id = p.id
        JOIN ordenes o ON oi.orden_id = o.id
        WHERE o.estado = 'pagada' AND p.activo = 1
        GROUP BY oi.platillo_id
        ORDER BY total DESC
        LIMIT ?
    """, (top_n,))
    return [
        {
            "platillo_id": r["platillo_id"],
            "nombre":      r["nombre"],
            "precio":      float(r["precio"]),
            "score":       r["total"],
            "razon":       "Más vendido",
        }
        for r in rows
    ]

def predecir_hora_actual(top_n=5) -> dict:

    ahora      = datetime.now()
    dia_semana = ahora.weekday()      # 0=lunes … 6=domingo
    hora_bloque = ahora.hour // 2     # bloques de 2h: 0=0-2, 1=2-4 … 11=22-24

    rows = DB.fetchall("""
        SELECT oi.platillo_id, p.nombre, p.precio,
               SUM(oi.cantidad) as total,
               CAST(strftime('%w', o.creada_en) AS INTEGER) as dow,
               CAST(strftime('%H', o.creada_en) AS INTEGER) / 2 as bloque
        FROM orden_items oi
        JOIN ordenes o  ON oi.orden_id   = o.id
        JOIN platillos p ON oi.platillo_id = p.id
        WHERE o.estado = 'pagada' AND p.activo = 1
        GROUP BY oi.platillo_id, dow, bloque
        ORDER BY total DESC
    """)

    DIAS = ["Domingo","Lunes","Martes","Miércoles","Jueves","Viernes","Sábado"]
    dow_sqlite = (dia_semana + 1) % 7

    mismo_dia_hora = [r for r in rows
                      if r["dow"] == dow_sqlite and r["bloque"] == hora_bloque]
    mismo_dia      = [r for r in rows if r["dow"] == dow_sqlite]

    candidatos = mismo_dia_hora or mismo_dia or rows

    totales = defaultdict(lambda: {"nombre": "", "precio": 0, "total": 0})
    for r in candidatos:
        totales[r["platillo_id"]]["nombre"]  = r["nombre"]
        totales[r["platillo_id"]]["precio"]  = float(r["precio"])
        totales[r["platillo_id"]]["total"]  += r["total"]

    top = sorted(totales.items(), key=lambda x: x[1]["total"], reverse=True)[:top_n]

    hora_label = f"{ahora.hour:02d}:00–{(ahora.hour+2):02d}:00"
    dia_label  = DIAS[dow_sqlite]

    return {
        "dia":       dia_label,
        "hora":      hora_label,
        "platillos": [
            {
                "platillo_id": pid,
                "nombre":      data["nombre"],
                "precio":      data["precio"],
                "ventas_hist": data["total"],
            }
            for pid, data in top
        ],
        "suficientes_datos": len(candidatos) >= 5,
    }

def analizar_horas_pico() -> list:

    rows = DB.fetchall("""
        SELECT CAST(strftime('%H', creada_en) AS INTEGER) as hora,
               COUNT(*) as ordenes,
               SUM(total) as ventas
        FROM ordenes
        WHERE estado = 'pagada'
        GROUP BY hora
        ORDER BY ordenes DESC
    """)
    FRANJAS = {
        range(6,11):  "Mañana",
        range(11,15): "Mediodía",
        range(15,18): "Tarde",
        range(18,22): "Noche",
        range(22,24): "Cierre",
        range(0,6):   "Madrugada",
    }
    def franja(h):
        for r, label in FRANJAS.items():
            if h in r: return label
        return "—"

    return [
        {
            "hora":    f"{r['hora']:02d}:00",
            "franja":  franja(r["hora"]),
            "ordenes": r["ordenes"],
            "ventas":  float(r["ventas"] or 0),
        }
        for r in rows
    ]


def detectar_combos_frecuentes(min_ocurrencias=3, top_n=8) -> list:

    ordenes = DB.fetchall("""
        SELECT orden_id, platillo_id, p.nombre
        FROM orden_items oi
        JOIN platillos p ON oi.platillo_id = p.id
        JOIN ordenes o ON oi.orden_id = o.id
        WHERE o.estado = 'pagada'
    """)

    por_orden = defaultdict(list)
    nombres   = {}
    for r in ordenes:
        por_orden[r["orden_id"]].append(r["platillo_id"])
        nombres[r["platillo_id"]] = r["nombre"]

    pares = Counter()
    for plats in por_orden.values():
        plats = list(set(plats)) 
        for i in range(len(plats)):
            for j in range(i+1, len(plats)):
                par = tuple(sorted([plats[i], plats[j]]))
                pares[par] += 1

    resultado = []
    for (a, b), count in pares.most_common(top_n * 2):
        if count >= min_ocurrencias:
            resultado.append({
                "platillo_a":  nombres.get(a, str(a)),
                "platillo_b":  nombres.get(b, str(b)),
                "ocurrencias": count,
                "sugerencia":  f"Se piden juntos {count} veces — considera un combo",
            })
        if len(resultado) >= top_n:
            break

    return resultado


def resumen_ia() -> dict:
    resultado = {
        "prediccion_ahora":  predecir_hora_actual(top_n=5),
        "horas_pico":        analizar_horas_pico()[:6],
        "combos_frecuentes": detectar_combos_frecuentes()[:5],
        "mas_vendidos":      _mas_vendidos_global(top_n=5),
        "generado_en":       datetime.now().strftime("%Y-%m-%d %H:%M"),
    }
    # Solo contadores; nunca nombres de clientes ni contenido de mensajes.
    logger.info(
        "Resumen IA generado: %d platillos predichos, %d franjas pico, "
        "%d combos, %d mas vendidos",
        len(resultado["prediccion_ahora"]["platillos"]),
        len(resultado["horas_pico"]),
        len(resultado["combos_frecuentes"]),
        len(resultado["mas_vendidos"]),
    )
    return resultado
