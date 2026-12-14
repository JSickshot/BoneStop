
import sys, os, socket, threading, tkinter as tk

IS_FROZEN = getattr(sys, 'frozen', False)
BASE    = os.path.dirname(sys.executable) if IS_FROZEN else os.path.dirname(os.path.abspath(__file__))
MEIPASS = sys._MEIPASS if IS_FROZEN else BASE

for p in (BASE, MEIPASS):
    if p not in sys.path:
        sys.path.insert(0, p)

import logging
_log_file = os.path.join(BASE, "bonestop_bot.log")
logging.basicConfig(
    level=logging.DEBUG,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[logging.FileHandler(_log_file, encoding="utf-8", mode="a")]
)
log = logging.getLogger("abrir_bot")

LOCK_PORT = 47821 

def _try_lock():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 0)
        s.bind(("127.0.0.1", LOCK_PORT))
        s.listen(1)
        return s
    except OSError:
        return None

def _toast(msg, color="#27AE60"):
    r = tk.Tk()
    r.overrideredirect(True)
    r.attributes("-topmost", True)
    r.configure(bg="#1C1C1C")
    W, H = 360, 72
    sw, sh = r.winfo_screenwidth(), r.winfo_screenheight()
    r.geometry(f"{W}x{H}+{(sw-W)//2}+{sh-H-80}")
    c = tk.Canvas(r, width=W, height=H, bg="#1C1C1C", highlightthickness=0)
    c.pack()
    c.create_rectangle(1, 1, W-1, H-1, outline=color, width=2)
    c.create_text(W//2, H//2, text=msg, fill="white",
                  font=("Segoe UI", 11), justify="center")
    r.after(3000, r.destroy)
    r.mainloop()

def _correr_bot(lock_sock):
    try:
        from bot import telegram_bot as bm
        bm.main()
    except Exception as e:
        log.exception(f"Bot terminó con error: {e}")
    finally:
        try:
            lock_sock.close()
        except Exception:
            pass

if __name__ == "__main__":
    lock = _try_lock()
    if lock is None:
        log.info("Bot ya estaba corriendo — no se abre otra instancia")
        _toast(" Bot ya esta corriendo\nNo se abre otra instancia", color="#E67E22")
    else:
        log.info("Arrancando bot independiente...")
        _toast("Iniciando BonesStop Bot...", color="#27AE60")
        t = threading.Thread(target=_correr_bot, args=(lock,), daemon=False)
        t.start()
        t.join()
