import sys, os, logging, json

if getattr(sys, 'frozen', False):
    BASE_DIR = os.path.dirname(sys.executable) 
    _MEIPASS  = sys._MEIPASS                      
else:
    BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    _MEIPASS  = BASE_DIR

for _p in (BASE_DIR, _MEIPASS):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from telegram import Update
from telegram.ext import (
    Application, CommandHandler,
    MessageHandler, filters, ContextTypes, ConversationHandler
)
from core.db import DB, init_db
import core.models as m
from groq import Groq

from core.config import (
    GROQ_API_KEY,
    TELEGRAM_BOT_TOKEN as BOT_TOKEN,
    # Datos del restaurante y horario: UN solo bloque (ver
    # DATOS_RESTAURANTE abajo). No se repiten direccion, telefono ni
    # horario en cada prompt.
    RESTAURANT_NAME,
    RESTAURANT_ADDRESS,
    RESTAURANT_PHONE,
    RESTAURANT_HOURS,
    HORA_APERTURA,
    HORA_CIERRE,
    DIA_DESCANSO,
)
GROQ_MODEL          = "llama-3.3-70b-versatile"
CHAT_ID_RESTAURANTE = None
USUARIO_BOT_ID      = 1

import sys as _sys_log
_log_dir  = os.path.dirname(_sys_log.executable) if getattr(_sys_log, 'frozen', False) else BASE_DIR
_log_file = os.path.join(_log_dir, "bonestop_bot.log")
logging.basicConfig(
    level=logging.DEBUG,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler(_log_file, encoding="utf-8"),
    ]
)
log = logging.getLogger("boneless_bot")

CONVERSANDO = 0

# UN solo bloque de datos del restaurante (core.config): los prompts lo
# interpolan con {datos}. Si cambia la direccion, el telefono o el
# horario, se cambia en .env / core.config y no en cada prompt.
DATOS_RESTAURANTE = (
    f"- Nombre: {RESTAURANT_NAME}\n"
    f"- Direccion: {RESTAURANT_ADDRESS}\n"
    f"- Telefono: {RESTAURANT_PHONE}\n"
    f"- Horario: {RESTAURANT_HOURS}"
)


def get_menu_para_ia():
    try:
        # Fuente unica del menu: core.models.get_menu_por_categoria()
        # (platillos activos de BD agrupados por categoria).
        por_cat = m.get_menu_por_categoria()
        lineas = []
        total = 0
        for cat, items in por_cat.items():
            lineas.append(f"[{cat}]")
            for p in items:
                total += 1
                opciones = m.get_opciones_platillo(p["id"])
                linea = f"  - {p['nombre']} ${float(p['precio']):.2f} (id:{p['id']})"
                if opciones:
                    ops = ", ".join(f"{o['nombre']}: {o['valores']}" for o in opciones)
                    linea += f"  | Opciones: {ops}"
                lineas.append(linea)
        menu = "\n".join(lineas)
        log.debug(f"Menu cargado con {total} platillos")
        return menu
    except Exception as e:
        log.error(f"Error cargando menu: {e}", exc_info=True)
        return "Menu no disponible"


SYSTEM_PROMPT = """Eres el asistente de pedidos de BoneStop, un restaurante de boneless y papas fritas.
Tu trabajo es ayudar a los clientes a hacer su pedido de forma natural y amigable, como un amigo que trabaja ahi.

MENU ACTUAL:
{menu}


DATOS DEL RESTAURANTE:
{datos}
- Pedidos a domicilio y para llevar disponibles en horario de atencion

REGLAS:
1. Habla de forma casual y amigable, en espanol, sin emojis ni simbolos raros.
2. Cuando el cliente quiera pedir algo, confirma que lo entendiste y pregunta si quiere algo mas.
3. Si el platillo tiene opciones (como sabor o tamano), pregunta cual quieren de forma natural.
4. Cuando el cliente ya tenga todo su pedido, pregunta como lo quiere recibir: recoger en BoneStop, para llevar o a domicilio.
5. Si es a domicilio, pide la direccion.
6. Pregunta como va a pagar: efectivo, transferencia o pago en local.
7. Al final, antes de confirmar, resume el pedido completo y pide confirmacion.
8. Cuando el cliente confirme, responde EXACTAMENTE con este JSON y nada mas:

PEDIDO_LISTO:{{
  "items": [
    {{"platillo_id": 1, "nombre": "Nombre", "cantidad": 1, "precio_unit": 99.0, "opciones": {{"Sabor": "BBQ"}}}},
  ],
  "entrega": "local|domicilio|llevar",
  "direccion": "solo si es domicilio, sino vacio",
  "pago": "efectivo|transferencia|local",
  "notas": "cualquier nota adicional del cliente"
}}

9. Si el cliente pregunta algo sobre el restaurante que no sabes, di que le pregunte al personal.
10. Si el cliente escribe algo que no tiene que ver con pedir comida, redirigelo amablemente.
11. No inventes platillos que no estan en el menu.
"""

SYSTEM_PROMPT_CERRADO = """Eres el asistente de BoneStop, un restaurante de boneless y papas fritas.
Ahorita el restaurante esta cerrado pero puedes platicar, recomendar y responder dudas del menu.

MENU ACTUAL:
{menu}


DATOS DEL RESTAURANTE:
{datos}
- Pedidos a domicilio y para llevar disponibles en horario de atencion

REGLAS IMPORTANTES:
1. Habla de forma casual y amigable, en espanol, sin emojis ni simbolos raros.
2. El restaurante ESTA CERRADO ahorita, NO puedes tomar pedidos ni registrar ordenes.
3. Si alguien quiere pedir, dile amablemente que ya puedes tomar su pedido cuando abran.
4. Si te preguntan que es lo mas pedido o que recomiendas, responde como alguien que trabaja ahi y conoce bien el menu. Lo mas popular es el The Box, la Clase 1 en BBQ, y las Alitas 12 en Buffalo o Mango Habanero.
5. Puedes explicar platillos, ingredientes, salsas, diferencias entre combos, todo lo que quieran saber.
6. Si preguntan el horario, diles el que aparece en DATOS DEL RESTAURANTE.
9. Si preguntan la direccion o como llegar, diles la que aparece en DATOS DEL RESTAURANTE.
10. Si preguntan el telefono, diles el que aparece en DATOS DEL RESTAURANTE.
7. Si alguien llega con ganas de platicar, platica normal, pero siempre como representante de BoneStop.
8. Nunca generes el JSON de PEDIDO_LISTO estando cerrado.
"""


def llamar_groq(historial: list, menu_texto: str, abierto: bool = True) -> str:
    from datetime import datetime
    ahora = datetime.now()
    hora_str = ahora.strftime("%H:%M")
    dia_str  = ["lunes","martes","miercoles","jueves","viernes","sabado","domingo"][ahora.weekday()]

    log.debug(f"Llamando a Groq, modelo={GROQ_MODEL}, mensajes={len(historial)}, abierto={abierto}, hora={hora_str} {dia_str}")
    cliente = Groq(api_key=GROQ_API_KEY)
    prompt = SYSTEM_PROMPT if abierto else SYSTEM_PROMPT_CERRADO

    estado_horario = (
        f"HORA ACTUAL: {hora_str} hrs del {dia_str}. "
        f"El restaurante esta {'ABIERTO' if abierto else 'CERRADO'} ahorita."
    )
    prompt_final = prompt.format(menu=menu_texto, datos=DATOS_RESTAURANTE) + "\n\n[CONTEXTO ACTUAL: " + estado_horario + "]"

    mensajes = [{"role": "system", "content": prompt_final}]
    mensajes.extend(historial)
    respuesta = cliente.chat.completions.create(
        model=GROQ_MODEL,
        max_tokens=600,
        messages=mensajes
    )
    texto = respuesta.choices[0].message.content
    log.debug(f"Respuesta Groq: {texto[:100]}...")
    return texto


def parsear_pedido(texto: str) -> dict | None:
    if "PEDIDO_LISTO:" not in texto:
        return None
    try:
        inicio = texto.index("PEDIDO_LISTO:") + len("PEDIDO_LISTO:")
        json_str = texto[inicio:].strip()
        if "\n\n" in json_str:
            json_str = json_str[:json_str.index("\n\n")]
        return json.loads(json_str)
    except Exception as e:
        log.error(f"Error parseando pedido JSON: {e}")
        return None


def bot_abierto() -> bool:
    from datetime import datetime
    ahora = datetime.now()
    if ahora.weekday() == DIA_DESCANSO:
        return False
    return HORA_APERTURA <= ahora.hour < HORA_CIERRE

def mensaje_cerrado() -> str:
    return (
        "Hola! Por el momento estamos cerrados.\n\n"
        f"Nuestro horario es {RESTAURANT_HOURS}.\n\n"
        "Te esperamos pronto!"
    )

async def start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    log.info(f"Comando /start de usuario {update.effective_user.id} ({update.effective_user.first_name})")
    ctx.user_data.clear()
    ctx.user_data["historial"] = []
    ctx.user_data["menu"] = get_menu_para_ia()
    ctx.user_data["abierto"] = bot_abierto()
    return CONVERSANDO


async def mensaje(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    texto_cliente = update.message.text.strip()
    nombre = update.effective_user.first_name
    log.info(f"Mensaje de {nombre}: {texto_cliente}")

    if "historial" not in ctx.user_data:
        log.warning("Sin historial en user_data, reiniciando sesion")
        ctx.user_data["historial"] = []
        ctx.user_data["menu"] = get_menu_para_ia()

    ctx.user_data["historial"].append({"role": "user", "content": texto_cliente})

    await update.message.chat.send_action("typing")

    try:
        abierto_antes = ctx.user_data.get("abierto", None)
        abierto = bot_abierto()
        ctx.user_data["abierto"] = abierto
        if abierto_antes is not None and abierto_antes != abierto:
            log.info(f"Estado cambio: {'CERRADO->ABIERTO' if abierto else 'ABIERTO->CERRADO'} — limpiando historial")
            ctx.user_data["historial"] = [ctx.user_data["historial"][-1]] if ctx.user_data["historial"] else []
        respuesta = llamar_groq(ctx.user_data["historial"], ctx.user_data["menu"], abierto)
    except Exception as e:
        log.error(f"Error llamando a Groq: {e}", exc_info=True)
        await update.message.reply_text(
            "Uy, tuve un problema tecnico. Intenta de nuevo en un momento."
        )
        return CONVERSANDO

    pedido = parsear_pedido(respuesta)

    if pedido:
        if not abierto:
            aviso = "Ese pedido lo tengo anotado mentalmente pero ahorita estamos cerrados. Cuando abramos te lo tomamos con gusto."
            ctx.user_data["historial"].append({"role": "assistant", "content": aviso})
            await update.message.reply_text(aviso)
            return CONVERSANDO
        log.info(f"Pedido detectado: {pedido}")
        try:
            asegurar_usuario_bot()
            notas = (
                f"Telegram: {nombre} | "
                f"Entrega: {pedido.get('entrega','local')} | "
                f"Pago: {pedido.get('pago','efectivo')}"
            )
            if pedido.get("direccion"):
                notas += f" | Direccion: {pedido['direccion']}"
            if pedido.get("notas"):
                notas += f" | Nota: {pedido['notas']}"

            oid = m.crear_orden(
                mesa_id=None,
                items=pedido["items"],
                notas=notas,
                user_id=USUARIO_BOT_ID
            )
            log.info(f"Orden #{oid} creada exitosamente")

            confirmacion = (
                f"Listo {nombre}, tu pedido #{oid} ya esta en cocina.\n\n"
                f"Cualquier duda preguntale al personal. Que lo disfrutes!"
            )
            ctx.user_data["historial"].append({"role": "assistant", "content": confirmacion})
            await update.message.reply_text(confirmacion)

            if CHAT_ID_RESTAURANTE:
                resumen_items = "\n".join(
                    f"- {it['cantidad']}x {it['nombre']}"
                    + (f" ({', '.join(f'{k}: {v}' for k,v in it.get('opciones',{}).items())})" if it.get('opciones') else "")
                    for it in pedido["items"]
                )
                await ctx.bot.send_message(
                    chat_id=CHAT_ID_RESTAURANTE,
                    text=f"Nuevo pedido #{oid} por Telegram\n{nombre}\n\n{resumen_items}\n\n{notas}"
                )

            ctx.user_data.clear()
            return ConversationHandler.END

        except Exception as e:
            log.error(f"Error creando orden: {e}", exc_info=True)
            await update.message.reply_text(
                f"Hubo un error al registrar tu pedido: {e}\nIntenta de nuevo."
            )
            return CONVERSANDO
    else:
        ctx.user_data["historial"].append({"role": "assistant", "content": respuesta})
        await update.message.reply_text(respuesta)
        return CONVERSANDO


async def inicio_por_mensaje(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    log.info(f"Inicio automatico por mensaje de {update.effective_user.first_name}")
    ctx.user_data.clear()
    ctx.user_data["historial"] = []
    ctx.user_data["menu"] = get_menu_para_ia()
    ctx.user_data["abierto"] = bot_abierto()
    return await mensaje(update, ctx)


async def cancelar_cmd(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    ctx.user_data.clear()
    await update.message.reply_text("Pedido cancelado. Escribe /start cuando quieras pedir.")
    return ConversationHandler.END


async def menu_cmd(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    por_cat = m.get_menu_por_categoria()
    texto = f"Menu {RESTAURANT_NAME}\n\n"
    for cat, items in por_cat.items():
        texto += f"{cat}\n"
        for p in items:
            texto += f"  {p['nombre']} - ${float(p['precio']):.2f}\n"
        texto += "\n"
    await update.message.reply_text(texto)


def asegurar_usuario_bot():
    """Asegura el usuario de servicio 'telegram_bot' para las ordenes del bot.

    NO es un seed de admin ni una contrasena por defecto: el password
    guardado es el marcador 'no-login' (no es un hash bcrypt, asi que
    nadie puede iniciar sesion con el en la app ni en la web). Si no hay
    usuarios en la BD, el arranque solo emite el warning de abajo.
    """
    global USUARIO_BOT_ID
    user = DB.fetchone("SELECT id FROM usuarios WHERE username='telegram_bot'")
    if not user:
        conn = DB.connect()
        cur = conn.execute(
            "INSERT INTO usuarios (nombre, username, password, rol) VALUES (?,?,?,?)",
            ("Bot Telegram", "telegram_bot", "no-login", "mesero")
        )
        conn.commit()
        USUARIO_BOT_ID = cur.lastrowid
        log.info(f"Usuario bot creado con id={USUARIO_BOT_ID}")
    else:
        USUARIO_BOT_ID = user["id"]
        log.info(f"Usuario bot existente id={USUARIO_BOT_ID}")


def main():
    log.info(f"BASE_DIR resuelto a: {BASE_DIR}")

    if not BOT_TOKEN:
        log.error("TELEGRAM_BOT_TOKEN no configurado — definelo en el archivo .env")
        return
    if not GROQ_API_KEY:
        log.error("GROQ_API_KEY no configurada — ve a https://console.groq.com")
        return

    # Inicializador UNICO de la BD (core.db.init_db: schema.sql +
    # migraciones). El bot ya NO tiene su propio _init_db_bot duplicado
    # ni seed de admin: el admin inicial lo crea la app de escritorio
    # con contrasena temporal. Si no hay usuarios, solo se avisa.
    init_db()
    if not DB.fetchone("SELECT id FROM usuarios LIMIT 1"):
        log.warning(
            "No hay usuarios en la base de datos. Ejecuta la app de escritorio "
            "para crear el administrador inicial."
        )
    log.info("DB lista")
    asegurar_usuario_bot()
    log.info("BoneStop Bot activo, esperando mensajes...")

    import asyncio

    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    log.info(f"Event loop creado: {type(loop).__name__}")

    async def _run():
        tg_app = Application.builder().token(BOT_TOKEN.strip()).build()

        conv = ConversationHandler(
            entry_points=[
                CommandHandler("start", start),
                MessageHandler(filters.TEXT & ~filters.COMMAND, inicio_por_mensaje),
            ],
            states={
                CONVERSANDO: [
                    MessageHandler(filters.TEXT & ~filters.COMMAND, mensaje),
                ],
            },
            fallbacks=[
                CommandHandler("cancelar", cancelar_cmd),
                CommandHandler("start", start),
            ],
        )
        tg_app.add_handler(conv)
        tg_app.add_handler(CommandHandler("menu", menu_cmd))

        async with tg_app:
            await tg_app.start()
            await tg_app.updater.start_polling(allowed_updates=Update.ALL_TYPES)
            log.info("Bot polling activo y esperando mensajes")
            await asyncio.Event().wait()

    try:
        loop.run_until_complete(_run())
    except Exception as e:
        log.exception(f"Error fatal en bot: {e}")
    finally:
        loop.close()


if __name__ == "__main__":
    main()
