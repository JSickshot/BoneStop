"""Generación de PDFs de reportes (corte de caja y ventas) con reportlab.

Módulo independiente de PyQt: recibe solo datos (dicts) y una ruta de salida.
Lo usa ``ui/panel_reportes.py``; también se puede llamar desde scripts.

Estructura de ``datos`` (la que devuelven ``core.models.corte_caja`` y
``core.models.reporte_ventas``)::

    {
        "num_ordenes": int,
        "total": float,
        "ordenes": [{"id", "mesa", "mesero", "metodo_pago", "total"}, ...],
        "por_platillo": [{"nombre", "cantidad", "subtotal"}, ...],  # solo ventas
    }

La fecha/rango se toma de ``datos["fecha"]`` / ``datos["fecha_ini"]`` /
``datos["fecha_fin"]`` cuando están presentes, o de los argumentos opcionales.
"""

import logging

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_RIGHT
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

logger = logging.getLogger(__name__)

ROJO = colors.HexColor("#C0392B")
GRIS = colors.HexColor("#333333")
GRIS_BORDE = colors.HexColor("#DDDDDD")
GRIS_FILA = colors.HexColor("#F9F9F9")

ESTILO_RESUMEN = [
    ("BACKGROUND", (0, 0), (-1, 0), ROJO),
    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
    ("FONTSIZE", (0, 0), (-1, -1), 11),
    ("ALIGN", (0, 0), (-1, -1), "CENTER"),
    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ("ROWHEIGHT", (0, 0), (-1, -1), 28),
    ("FONTNAME", (0, 1), (-1, 1), "Helvetica-Bold"),
    ("FONTSIZE", (0, 1), (-1, 1), 13),
    ("TEXTCOLOR", (0, 1), (-1, 1), ROJO),
    ("BOX", (0, 0), (-1, -1), 1, GRIS_BORDE),
    ("INNERGRID", (0, 0), (-1, -1), 0.5, GRIS_BORDE),
]

ESTILO_DETALLE = [
    ("BACKGROUND", (0, 0), (-1, 0), ROJO),
    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
    ("FONTSIZE", (0, 0), (-1, -1), 10),
    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ("ROWHEIGHT", (0, 0), (-1, -1), 22),
    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, GRIS_FILA]),
    ("BOX", (0, 0), (-1, -1), 1, GRIS_BORDE),
    ("INNERGRID", (0, 0), (-1, -1), 0.5, GRIS_BORDE),
]


def _estilos():
    """Estilos de párrafo compartidos por ambos reportes."""
    return {
        "titulo": ParagraphStyle(
            "titulo", fontSize=22, fontName="Helvetica-Bold",
            textColor=ROJO, alignment=TA_CENTER, spaceAfter=4,
        ),
        "sub": ParagraphStyle(
            "sub", fontSize=11, fontName="Helvetica",
            textColor=GRIS, alignment=TA_CENTER, spaceAfter=16,
        ),
        "sec": ParagraphStyle(
            "sec", fontSize=13, fontName="Helvetica-Bold",
            textColor=GRIS, spaceAfter=6,
        ),
        "total": ParagraphStyle(
            "total", fontSize=16, fontName="Helvetica-Bold",
            textColor=ROJO, alignment=TA_RIGHT,
        ),
    }


def _totales_por_metodo(ordenes):
    """Suma de totales agrupada por método de pago (sin datos personales)."""
    metodos = {}
    for o in ordenes:
        mp = o.get("metodo_pago") or "Sin metodo"
        metodos[mp] = metodos.get(mp, 0) + float(o["total"])
    return metodos


def _tabla_resumen(datos):
    """Tabla resumen: órdenes, total y desglose por método de pago."""
    metodos = _totales_por_metodo(datos["ordenes"])
    resumen = [
        ["Ordenes", "Total", "Efectivo", "Tarjeta", "Transferencia"],
        [
            str(datos["num_ordenes"]),
            f"${datos['total']:.2f}",
            f"${metodos.get('efectivo', 0):.2f}",
            f"${metodos.get('tarjeta', 0):.2f}",
            f"${metodos.get('transferencia', 0):.2f}",
        ],
    ]
    tabla = Table(resumen, colWidths=[3.2 * cm] * 5)
    tabla.setStyle(TableStyle(ESTILO_RESUMEN))
    return tabla


def _tabla_ordenes(ordenes, col_metodo=4 * cm, repeat_rows=1):
    """Tabla detalle de órdenes: #, mesa, mesero, método, total."""
    filas = [["#", "Mesa", "Mesero", "Metodo de pago", "Total"]]
    for o in ordenes:
        filas.append([
            str(o["id"]),
            o.get("mesa") or "--",
            o.get("mesero") or "--",
            o.get("metodo_pago") or "--",
            f"${float(o['total']):.2f}",
        ])
    tabla = Table(
        filas,
        colWidths=[1.5 * cm, 2.5 * cm, 4 * cm, col_metodo, 2.8 * cm],
        repeatRows=repeat_rows,
    )
    tabla.setStyle(TableStyle(ESTILO_DETALLE + [
        ("ALIGN", (4, 0), (4, -1), "RIGHT"),
        ("ALIGN", (0, 0), (0, -1), "CENTER"),
    ]))
    return tabla


def _tabla_top_platillos(por_platillo):
    """Tabla de top platillos vendidos."""
    filas = [["Platillo", "Cantidad", "Subtotal"]]
    for p in por_platillo:
        filas.append([
            p["nombre"],
            str(p["cantidad"]),
            f"${float(p['subtotal']):.2f}",
        ])
    tabla = Table(filas, colWidths=[9 * cm, 3 * cm, 3 * cm])
    tabla.setStyle(TableStyle(ESTILO_DETALLE + [
        ("ALIGN", (1, 0), (-1, -1), "CENTER"),
    ]))
    return tabla


def _doc(ruta):
    return SimpleDocTemplate(
        ruta, pagesize=letter,
        leftMargin=2 * cm, rightMargin=2 * cm,
        topMargin=2 * cm, bottomMargin=2 * cm,
    )


def generar_pdf_corte(datos, ruta, fecha=None):
    """Genera el PDF del corte de caja diario.

    :param datos: dict con ``num_ordenes``, ``total`` y ``ordenes``.
    :param ruta: ruta del archivo PDF a escribir.
    :param fecha: fecha del corte (``"YYYY-MM-DD"``); si se omite se usa
        ``datos.get("fecha")``.
    """
    fecha = fecha or datos.get("fecha") or "—"
    estilos = _estilos()
    story = [
        Paragraph("BONESTOP", estilos["titulo"]),
        Paragraph(f"Corte de Caja  -  {fecha}", estilos["sub"]),
        Spacer(1, 0.3 * cm),
        _tabla_resumen(datos),
        Spacer(1, 0.6 * cm),
        Paragraph("Detalle de Ordenes", estilos["sec"]),
        _tabla_ordenes(datos["ordenes"]),
        Spacer(1, 0.4 * cm),
        Paragraph(f"TOTAL DEL DIA: ${datos['total']:.2f}", estilos["total"]),
    ]
    _doc(ruta).build(story)
    logger.info(
        "PDF de corte generado: %d ordenes, ruta=%s", datos["num_ordenes"], ruta
    )


def generar_pdf_ventas(datos, ruta, fecha_ini=None, fecha_fin=None):
    """Genera el PDF del reporte de ventas.

    :param datos: dict con ``num_ordenes``, ``total``, ``ordenes`` y
        opcionalmente ``por_platillo``.
    :param ruta: ruta del archivo PDF a escribir.
    :param fecha_ini: inicio del rango; si se omite se usa
        ``datos.get("fecha_ini")``.
    :param fecha_fin: fin del rango; si se omite se usa
        ``datos.get("fecha_fin")``.
    """
    fecha_ini = fecha_ini or datos.get("fecha_ini") or "—"
    fecha_fin = fecha_fin or datos.get("fecha_fin") or "—"
    estilos = _estilos()
    story = [
        Paragraph("BONESTOP", estilos["titulo"]),
        Paragraph(f"Reporte de Ventas  -  {fecha_ini} al {fecha_fin}", estilos["sub"]),
        Spacer(1, 0.3 * cm),
        _tabla_resumen(datos),
        Spacer(1, 0.6 * cm),
    ]
    if datos.get("por_platillo"):
        story.append(Paragraph("Top Platillos Vendidos", estilos["sec"]))
        story.append(_tabla_top_platillos(datos["por_platillo"]))
        story.append(Spacer(1, 0.6 * cm))
    story.append(Paragraph("Detalle de Ordenes", estilos["sec"]))
    story.append(_tabla_ordenes(datos["ordenes"], col_metodo=3.5 * cm))
    story.append(Spacer(1, 0.4 * cm))
    story.append(Paragraph(f"TOTAL: ${datos['total']:.2f}", estilos["total"]))
    _doc(ruta).build(story)
    logger.info(
        "PDF de ventas generado: %d ordenes (%s a %s), ruta=%s",
        datos["num_ordenes"], fecha_ini, fecha_fin, ruta,
    )
