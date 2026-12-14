
import tkinter as tk
import sys, os, time, threading, socket, logging

IS_FROZEN = getattr(sys, 'frozen', False)

if IS_FROZEN:
    BASE    = os.path.dirname(sys.executable)
    MEIPASS = sys._MEIPASS
else:
    BASE    = os.path.dirname(os.path.abspath(__file__))
    MEIPASS = BASE

for _p in (BASE, MEIPASS):
    if _p not in sys.path:
        sys.path.insert(0, _p)

_log_file = os.path.join(BASE, "bonestop.log")
logging.basicConfig(
    level=logging.DEBUG,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.FileHandler(_log_file, encoding="utf-8", mode="w"),
    ]
)
log = logging.getLogger("iniciar")
log.info(f"Arrancando BoneStop | IS_FROZEN={IS_FROZEN} | BASE={BASE} | MEIPASS={MEIPASS}")

BG    = "#1C1C1C"
ROJO  = "#C0392B"
TEXTO = "#F0F0F0"
MUTED = "#888888"
VERDE = "#27AE60"


def flask_activo():
    from core import config
    try:
        with socket.create_connection(("127.0.0.1", config.FLASK_PORT), timeout=1):
            return True
    except OSError:
        return False


def arrancar_flask():
    from core import config
    try:
        log.info("Iniciando Flask...")
        for p in (BASE, MEIPASS):
            if p not in sys.path:
                sys.path.insert(0, p)
        from web import server as srv
        srv.init_db()
        log.info("Flask DB inicializada OK")
        try:
            import migrar_db
            migrar_db.migrar_cancelada()
        except Exception as _me:
            log.warning(f"migrar_cancelada: {_me}")
        srv.app.run(host=config.FLASK_HOST, port=config.FLASK_PORT,
                    debug=False, use_reloader=False)
    except Exception as e:
        log.exception(f"Error fatal Flask: {e}")


def arrancar_bot():
    import subprocess
    try:
        if IS_FROZEN:
            bot_exe = os.path.join(BASE, "BonesStop Bot.exe")
            if not os.path.exists(bot_exe):
                bot_exe = sys.executable
                args = [bot_exe, "--solo-bot"]
            else:
                args = [bot_exe]
        else:
            pythonw = sys.executable.replace("python.exe", "pythonw.exe")
            if not os.path.exists(pythonw):
                pythonw = sys.executable
            args = [pythonw, os.path.join(BASE, "abrir_bot.pyw")]

        log.info(f"Lanzando bot como proceso separado: {args}")
        proc = subprocess.Popen(
            args,
            creationflags=subprocess.CREATE_NO_WINDOW if IS_FROZEN else 0,
        )
        log.info(f"Bot proceso PID={proc.pid}")
    except Exception as e:
        log.exception(f"Error lanzando bot: {e}")


def arrancar_app():
    try:
        log.info("Iniciando App escritorio...")
        for p in (BASE, MEIPASS):
            if p not in sys.path:
                sys.path.insert(0, p)
        import main as main_mod
        main_mod.main()
    except Exception as e:
        log.exception(f"Error fatal App: {e}")


def bot_configurado():
    """Comprueba que el bot tenga sus secretos en la configuracion (.env)."""
    try:
        from core import config
        if not config.TELEGRAM_BOT_TOKEN:
            return False, "falta TELEGRAM_BOT_TOKEN"
        if not config.GROQ_API_KEY:
            return False, "falta GROQ_API_KEY"
        return True, "ok"
    except Exception as e:
        return False, str(e)


class Splash(tk.Tk):
    def __init__(self):
        super().__init__()
        self.overrideredirect(True)
        self.attributes("-topmost", True)
        self.configure(bg=BG)

        W, H = 460, 500
        sw = self.winfo_screenwidth()
        sh = self.winfo_screenheight()
        self.geometry(f"{W}x{H}+{(sw-W)//2}+{(sh-H)//2}")
        self._W = W
        self._build(W, H)
        self.after(300, lambda: threading.Thread(
            target=self._secuencia, daemon=True).start())

    def _build(self, W, H):
        c = tk.Canvas(self, width=W, height=H, bg=BG, highlightthickness=0)
        c.pack()
        self._c = c
        c.create_rectangle(1, 1, W-1, H-1, outline=ROJO, width=2)

        assets_dir = os.path.join(MEIPASS, "assets")
        logo_path  = os.path.join(assets_dir, "logo_nobg.png")
        if not os.path.exists(logo_path):
            logo_path = os.path.join(assets_dir, "logo.png")

        logo_cargado = False
        if os.path.exists(logo_path):
            try:
                from PIL import Image, ImageTk
                img = Image.open(logo_path).convert("RGBA")
                img.thumbnail((200, 200), Image.LANCZOS)
                self._img = ImageTk.PhotoImage(img)
                c.create_image(W//2, 120, image=self._img, anchor="center")
                logo_cargado = True
            except Exception as e:
                log.warning(f"No se pudo cargar logo: {e}")

        if not logo_cargado:
            c.create_text(W//2, 120, text="BS", font=("Arial Black", 52, "bold"), fill=ROJO)

        c.create_text(W//2, 238, text="BONESTOP",    font=("Arial Black", 24, "bold"), fill=TEXTO)
        c.create_text(W//2, 262, text="Boneless y French Fries", font=("Arial", 11), fill=MUTED)
        c.create_line(50, 284, W-50, 284, fill="#333")

        self._id_estado = c.create_text(W//2, 304, text="Iniciando...",
                                        font=("Arial", 11), fill=MUTED)
        c.create_rectangle(50, 322, W-50, 336, fill="#2A2A2A", outline="#333")
        self._id_barra  = c.create_rectangle(50, 322, 50, 336, fill=ROJO, outline="")

        self._pasos = {}
        for label, y in [("Servidor web", 362), ("Bot Telegram", 388), ("Aplicacion", 414)]:
            self._pasos[label] = c.create_text(W//2, y, text=f"o  {label}",
                                               font=("Arial", 10), fill=MUTED)
        c.create_text(W-10, H-8, text="v1.0", font=("Arial", 8), fill="#333", anchor="se")

    def _estado(self, msg):
        self.after(0, lambda: self._c.itemconfig(self._id_estado, text=msg))

    def _progreso(self, pct):
        x2 = 50 + int((self._W - 100) * pct)
        self.after(0, lambda: self._c.coords(self._id_barra, 50, 322, x2, 336))

    def _paso(self, label, estado):
        iconos = {"ok": ("OK", VERDE), "error": ("ERR", "#E74C3C"),
                  "skip": ("--", MUTED), "activo": ("...", VERDE)}
        texto, color = iconos.get(estado, ("o", MUTED))
        iid = self._pasos[label]
        self.after(0, lambda: self._c.itemconfig(iid, text=f"{texto}  {label}", fill=color))

    def _secuencia(self):
        self._estado("Iniciando bot de Telegram")
        self._progreso(0.12)

        bot_ok, bot_razon = bot_configurado()
        if not bot_ok:
            self._paso("Bot Telegram", "skip")
            if bot_razon not in ("archivo no encontrado",):
                self._estado(f"Bot: {bot_razon}")
                log.warning(f"Bot omitido: {bot_razon}")
                time.sleep(1.5)
        else:
            t_bot = threading.Thread(target=arrancar_bot, daemon=True)
            t_bot.start()
            time.sleep(2.5)  
            self._paso("Bot Telegram", "ok")

        self._progreso(0.42)

        self._estado("Iniciando servidor web...")
        self._progreso(0.50)

        if flask_activo():
            self._paso("Servidor web", "activo")
        else:
            t_flask = threading.Thread(target=arrancar_flask, daemon=True)
            t_flask.start()
            for _ in range(16):
                time.sleep(0.5)
                if flask_activo():
                    break
            ok_flask = flask_activo()
            self._paso("Servidor web", "ok" if ok_flask else "error")
            if not ok_flask:
                self._estado("Error servidor - revisa bonestop.log")
                log.error("Flask no inicio en 8 segundos")

        self._progreso(0.80)

        self._estado("Abriendo aplicacion...")
        self._progreso(0.88)
        time.sleep(0.3)

        t_app = threading.Thread(target=arrancar_app, daemon=False)
        t_app.start()
        self._paso("Aplicacion", "ok")

        self._progreso(1.0)
        self._estado("Listo!")
        time.sleep(1.8)
        self.after(0, self.destroy)


if __name__ == "__main__":
    Splash().mainloop()
