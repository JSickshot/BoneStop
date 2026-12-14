"""
boneless/web/server.py
Servidor Flask para acceso desde tablet/celular vía WiFi.
Comparte la misma base de datos SQLite que la app de escritorio.

Uso:
    python web/server.py
    Abre en la tablet: http://[IP-de-la-PC]:5000
"""
import sys, os

# ── Resolucion de rutas compatible con .exe y script normal ───────────────────
def _resolver_base():
    """
    Siempre se llama en tiempo de ejecucion (no al importar) para que
    sys._MEIPASS ya exista cuando corre como .exe de PyInstaller.
    """
    if getattr(sys, 'frozen', False):
        return sys._MEIPASS
    try:
        return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    except NameError:
        return os.path.dirname(os.path.dirname(os.path.abspath(sys.argv[0])))

# Asegurar sys.path con la base correcta
_base_now = _resolver_base()
if _base_now not in sys.path:
    sys.path.insert(0, _base_now)

from flask import (
    Flask, render_template, request, redirect,
    url_for, session, jsonify, flash
)
from functools import wraps
from jinja2 import FileSystemLoader
import core.models as m
from core.db import DB
import json

# ── Configuracion Flask (core.config la crea otro worker en paralelo) ───────
# Interfaz asumida: FLASK_SECRET_KEY, FLASK_HOST, FLASK_PORT y
# get_flask_secret_key(). Si core.config aun no existe, fallback a
# variables de entorno; si tampoco hay clave, se genera una efimera por
# proceso (las sesiones no sobreviven al reinicio) y se avisa.
# NUNCA se deja una clave secreta hardcodeada en el codigo.
try:
    from core.config import FLASK_HOST, FLASK_PORT, get_flask_secret_key
    _SECRET_KEY = get_flask_secret_key()
except ImportError:
    import secrets
    FLASK_HOST = os.environ.get("FLASK_HOST", "0.0.0.0")
    FLASK_PORT = int(os.environ.get("FLASK_PORT", "5000"))
    _SECRET_KEY = os.environ.get("FLASK_SECRET_KEY") or os.environ.get("SECRET_KEY")
    if not _SECRET_KEY:
        _SECRET_KEY = secrets.token_hex(32)
        print("ADVERTENCIA: sin FLASK_SECRET_KEY configurada; se genero una "
              "clave efimera (las sesiones web no sobreviviran al reinicio).")


class _LazyLoader(FileSystemLoader):
    """
    Resuelve la carpeta de templates en cada request, no al crear la app.
    Esto es necesario en PyInstaller porque sys._MEIPASS puede no estar
    listo cuando el modulo se importa por primera vez.
    """
    def __init__(self):
        super().__init__("/")   # ruta provisional

    def _path(self):
        return os.path.join(_resolver_base(), 'web', 'templates')

    def get_source(self, environment, template):
        self.searchpath = [self._path()]
        return super().get_source(environment, template)

    def list_templates(self):
        self.searchpath = [self._path()]
        return super().list_templates()


app = Flask(__name__)
app.secret_key = _SECRET_KEY
app.jinja_loader = _LazyLoader()

@app.template_filter('from_json')
def from_json_filter(value):
    try:
        return json.loads(value) if isinstance(value, str) else value
    except Exception:
        return {}    # <-- resuelve templates en tiempo de request


# ── Helpers de sesión ─────────────────────────────────────────────────────────

def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("login"))
        # Cambio de contrasena obligado: no se deja usar nada mas hasta
        # pasar por /cambiar-password (ver login() y cambiar_password()).
        if session.get("cambio_password_obligatorio"):
            return redirect(url_for("cambiar_password"))
        return f(*args, **kwargs)
    return decorated


def get_session_user():
    if "user_id" not in session:
        return None
    return DB.fetchone("SELECT * FROM usuarios WHERE id=?", (session["user_id"],))


def roles_required(*roles):
    def decorator(f):
        @wraps(f)
        def decorated(*args, **kwargs):
            if session.get("user_rol") not in roles:
                flash("No tienes permiso para eso.", "error")
                return redirect(url_for("index"))
            return f(*args, **kwargs)
        return decorated
    return decorator


# Roles que pueden llevar una orden a cada estado (ademas de lo que
# permite la maquina de estados de core.models). 'pagada' es solo de
# caja/admin; 'en_preparacion' y 'lista' solo de cocina/admin.
ROLES_POR_ESTADO = {
    "en_preparacion": {"cocina", "admin", "superuser"},
    "lista":          {"cocina", "admin", "superuser"},
    "pagada":         {"caja", "admin", "superuser"},
    "cancelada":      {"admin", "superuser", "mesero", "cocina", "caja"},
}


def _limpiar_items(items):
    """Del JSON del cliente solo se aceptan platillo_id y cantidad
    (mas opciones/notas). El precio NUNCA viene del cliente: lo lee
    core.models.crear_orden desde platillos.precio en BD."""
    limpios = []
    for it in items or []:
        if not isinstance(it, dict):
            continue
        limpios.append({
            "platillo_id": it.get("platillo_id"),
            "cantidad":    it.get("cantidad"),
            "opciones":    it.get("opciones", {}) or {},
            "notas":       it.get("notas", "") or "",
        })
    return limpios


# ── Auth ──────────────────────────────────────────────────────────────────────

@app.route("/login", methods=["GET", "POST"])
def login():
    error = None
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        try:
            import bcrypt
            user = DB.fetchone(
                "SELECT * FROM usuarios WHERE username=? AND activo=1", (username,)
            )
            if not user or not bcrypt.checkpw(password.encode(), user["password"].encode()):
                raise ValueError("Usuario o contraseña incorrectos.")
            session["user_id"]     = user["id"]
            session["user_nombre"] = user["nombre"]
            session["user_rol"]    = user["rol"]
            # Cambio de contrasena obligado (columna debe_cambiar_password,
            # la pone el admin temporal del primer arranque): se fuerza el
            # paso por /cambiar-password antes de usar la web.
            if user.get("debe_cambiar_password"):
                session["cambio_password_obligatorio"] = True
                return redirect(url_for("cambiar_password"))
            return redirect(url_for("index"))
        except ValueError as e:
            error = str(e)
    return render_template("login.html", error=error)


@app.route("/cambiar-password", methods=["GET", "POST"])
def cambiar_password():
    """Cambio de contrasena obligado tras el login.

    Ruta minima (sin panel de usuarios): solo cambia la contrasena del
    usuario de la sesion y quita la marca debe_cambiar_password. La
    gestion de usuarios sigue en la app de escritorio
    (ui/panel_usuarios.py). No usa @login_required porque ese decorador
    redirige aqui mismo cuando el flag esta puesto.
    """
    if "user_id" not in session:
        return redirect(url_for("login"))
    error = None
    if request.method == "POST":
        nueva = request.form.get("nueva_password", "")
        confirmar = request.form.get("confirmar_password", "")
        if nueva != confirmar:
            error = "Las contraseñas no coinciden."
        else:
            try:
                from core import auth as _auth
                _auth.cambiar_password(session["user_id"], nueva)
                session.pop("cambio_password_obligatorio", None)
                flash("Contraseña actualizada.", "success")
                return redirect(url_for("index"))
            except Exception as e:
                error = str(e)
    return render_template("cambiar_password.html", error=error)


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


# ── Index ─────────────────────────────────────────────────────────────────────

@app.route("/")
@login_required
def index():
    pendientes = len(m.get_ordenes(estado="pendiente"))
    en_prep    = len(m.get_ordenes(estado="en_preparacion"))
    listas     = len(m.get_ordenes(estado="lista"))
    return render_template("index.html",
                           rol=session["user_rol"],
                           nombre=session["user_nombre"],
                           pendientes=pendientes,
                           en_prep=en_prep,
                           listas=listas)


# ── Órdenes ───────────────────────────────────────────────────────────────────

@app.route("/ordenes")
@login_required
def ordenes():
    estado = request.args.get("estado")
    lista = m.get_ordenes(estado=estado or None)
    return render_template("ordenes.html", ordenes=lista, estado_filtro=estado or "")


@app.route("/ordenes/nueva", methods=["GET", "POST"])
@login_required
@roles_required("admin", "superuser", "mesero")
def nueva_orden():
    if request.method == "POST":
        data    = request.get_json(silent=True) or {}
        mesa_id = data.get("mesa_id") or None
        items   = data.get("items", [])
        notas   = data.get("notas", "")
        uid     = session["user_id"]   # <-- user_id directo de la sesión Flask

        if not items:
            return jsonify({"ok": False, "error": "Agrega al menos un platillo."}), 400

        try:
            oid = m.crear_orden(mesa_id, _limpiar_items(items), notas, user_id=uid)
            return jsonify({"ok": True, "orden_id": oid})
        except Exception as e:
            return jsonify({"ok": False, "error": str(e)}), 400

    # GET — mostrar formulario
    # Menu agrupado por categoria: fuente unica core.models (BD).
    por_cat = m.get_menu_por_categoria()
    mesas   = m.get_mesas()

    return render_template("nueva_orden.html", por_cat=por_cat, mesas=mesas)


@app.route("/ordenes/<int:oid>/estado", methods=["POST"])
@login_required
def cambiar_estado(oid):
    nuevo  = m._normalizar_estado(request.form.get("estado"))
    metodo = request.form.get("metodo_pago") or None
    uid    = session["user_id"]   # <-- user_id directo de la sesión Flask
    # Control de roles por estado destino (ademas de la maquina de
    # estados de core.models, que valida la transicion en si).
    permitidos = ROLES_POR_ESTADO.get(nuevo)
    if permitidos is not None and session.get("user_rol") not in permitidos:
        flash(f"Tu rol ({session.get('user_rol')}) no puede llevar una orden a '{nuevo}'.", "error")
        return redirect(request.referrer or url_for("ordenes"))
    try:
        m.cambiar_estado_orden(oid, nuevo, metodo, user_id=uid)
        flash("Estado actualizado.", "success")
    except Exception as e:
        flash(str(e), "error")
    return redirect(request.referrer or url_for("ordenes"))


@app.route("/ordenes/<int:oid>/cobro-directo", methods=["POST"])
@login_required
@roles_required("admin", "superuser", "mesero")
def cobro_directo(oid):
    """Pasa una orden pendiente a 'lista' (lista para cobrar) SIN saltarse
    la maquina de estados: pendiente -> en_preparacion -> lista.

    NO cobra: solo deja la orden lista para cobrar; el pago se registra
    despues en esta misma vista, con metodo de pago obligatorio (el
    formulario de 'lista' exige metodo_pago). El paso por
    en_preparacion no imprime ticket de cocina (imprimir_cocina=False),
    igual que la orden directa de /ordenes/nueva/directa: no pasa por
    cocina, va directo a cobro.
    """
    uid = session["user_id"]
    try:
        m.cambiar_estado_orden(oid, "en_preparacion", None, user_id=uid,
                               imprimir_cocina=False)
        m.cambiar_estado_orden(oid, "lista", None, user_id=uid)
        flash("Orden lista para cobrar.", "success")
    except Exception as e:
        flash(str(e), "error")
    return redirect(request.referrer or url_for("ordenes"))


@app.route("/ordenes/<int:oid>")
@login_required
def ver_orden(oid):
    orden = m.get_orden(oid)
    if not orden:
        flash("Orden no encontrada.", "error")
        return redirect(url_for("ordenes"))
    items = m.get_items_orden(oid)
    for it in items:
        try:
            it["opciones_dict"] = json.loads(it["opciones"] or "{}")
        except Exception:
            it["opciones_dict"] = {}
    return render_template("ver_orden.html", orden=orden, items=items,
                           rol=session.get("user_rol", ""))


# ── Agregar items a orden existente ──────────────────────────────────────────

@app.route("/ordenes/<int:oid>/agregar", methods=["POST"])
@login_required
@roles_required("admin", "superuser", "mesero")
def agregar_items(oid):
    data  = request.get_json(silent=True) or {}
    items = data.get("items", [])
    uid   = session["user_id"]
    if not items:
        return jsonify({"ok": False, "error": "Agrega al menos un item."}), 400
    try:
        m.agregar_items_orden(oid, _limpiar_items(items), user_id=uid)
        return jsonify({"ok": True})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 400


# ── API ───────────────────────────────────────────────────────────────────────

@app.route("/api/platillo/<int:pid>/opciones")
@login_required
def api_opciones(pid):
    return jsonify(m.get_opciones_platillo(pid))


# ── Pagina web agregar items ─────────────────────────────────────────────────

@app.route("/ordenes/<int:oid>/agregar", methods=["GET"])
@login_required
@roles_required("admin", "superuser", "mesero")
def agregar_items_page(oid):
    orden = m.get_orden(oid)
    if not orden:
        flash("Orden no encontrada.", "error")
        return redirect(url_for("ordenes"))
    if orden["estado"] not in ("pendiente", "en_preparacion"):
        flash("Solo se pueden agregar items a ordenes pendientes o en preparacion.", "error")
        return redirect(url_for("ordenes"))
    items_actuales = m.get_items_orden(oid)
    # Menu agrupado por categoria: fuente unica core.models (BD).
    por_cat = m.get_menu_por_categoria()
    return render_template("agregar_items.html",
                           orden=orden,
                           items_actuales=items_actuales,
                           por_cat=por_cat)


# ── Gestión de mesas (web) ───────────────────────────────────────────────────

@app.route("/mesas", methods=["GET"])
@login_required
@roles_required("admin", "superuser")
def mesas_page():
    mesas = m.get_mesas()
    return render_template("mesas.html", mesas=mesas)


@app.route("/mesas/agregar", methods=["POST"])
@login_required
@roles_required("admin", "superuser")
def mesa_agregar():
    nombre = request.form.get("nombre", "").strip()
    if nombre:
        try:
            DB.execute("INSERT INTO mesas (nombre) VALUES (?)", (nombre,), commit=True)
            flash(f"Mesa '{nombre}' agregada.", "success")
        except Exception as e:
            flash(str(e), "error")
    return redirect(url_for("mesas_page"))


@app.route("/mesas/<int:mid>/renombrar", methods=["POST"])
@login_required
@roles_required("admin", "superuser")
def mesa_renombrar(mid):
    nombre = request.form.get("nombre", "").strip()
    if nombre:
        DB.execute("UPDATE mesas SET nombre=? WHERE id=?", (nombre, mid), commit=True)
        flash("Mesa actualizada.", "success")
    return redirect(url_for("mesas_page"))


@app.route("/mesas/<int:mid>/eliminar", methods=["POST"])
@login_required
@roles_required("admin", "superuser")
def mesa_eliminar(mid):
    DB.execute("UPDATE mesas SET activa=0 WHERE id=?", (mid,), commit=True)
    flash("Mesa eliminada.", "success")
    return redirect(url_for("mesas_page"))


# ── Orden directa a cobro (sin pasar por cocina) ──────────────────────────────

@app.route("/ordenes/nueva/directa", methods=["POST"])
@login_required
@roles_required("admin", "superuser", "mesero")
def nueva_orden_directa():
    data    = request.get_json(silent=True) or {}
    mesa_id = data.get("mesa_id") or None
    items   = data.get("items", [])
    notas   = data.get("notas", "")
    uid     = session["user_id"]

    if not items:
        return jsonify({"ok": False, "error": "Agrega al menos un platillo."}), 400

    try:
        oid = m.crear_orden(mesa_id, _limpiar_items(items), notas, user_id=uid)
        # Directa a cobro: la maquina de estados no permite
        # pendiente -> lista, asi que pasa por en_preparacion y luego a
        # lista (lista = listo para cobrar).
        # DECISION: el paso por en_preparacion NO imprime ticket de
        # cocina (imprimir_cocina=False). La orden directa no pasa por
        # cocina: va directo a cobro, asi que un ticket de cocina seria
        # ruido (y comida que nadie prepara). El ticket de venta si se
        # imprime al marcarla pagada.
        m.cambiar_estado_orden(oid, "en_preparacion", None, user_id=uid,
                               imprimir_cocina=False)
        m.cambiar_estado_orden(oid, "lista", None, user_id=uid)
        return jsonify({"ok": True, "orden_id": oid})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 400


# ── Cocina ────────────────────────────────────────────────────────────────────

@app.context_processor
def inject_helpers():
    return dict(get_items=m.get_items_orden)


@app.route("/cocina")
@login_required
@roles_required("admin", "superuser", "cocina")
def cocina():
    pendientes     = m.get_ordenes(estado="pendiente")
    en_preparacion = m.get_ordenes(estado="en_preparacion")
    return render_template("cocina.html",
                           pendientes=pendientes,
                           en_preparacion=en_preparacion)


# ── Arranque ──────────────────────────────────────────────────────────────────

def init_db():
    """Inicializa la DB con el init_db unico de core.db (schema.sql +
    migraciones). Ya no importa main.py."""
    from core.db import init_db as _init_db_core
    _init_db_core()


if __name__ == "__main__":
    # ── Logging a archivo (util para diagnosticar errores en .exe) ────────────
    import logging, socket
    if getattr(sys, 'frozen', False):
        log_dir = os.path.dirname(sys.executable)
    else:
        log_dir = _resolver_base()
    log_file = os.path.join(log_dir, "bonestop_server.log")
    logging.basicConfig(
        filename=log_file,
        level=logging.ERROR,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
    )

    try:
        init_db()
    except Exception as e:
        logging.exception("Error en init_db al arrancar servidor")
        print(f"ERROR init_db: {e}")
        raise

    try:
        ip = socket.gethostbyname(socket.gethostname())
    except Exception:
        ip = "127.0.0.1"

    print("\nBoneStop POS - Servidor Web")
    print("─" * 42)
    print(f"  Local:   http://localhost:{FLASK_PORT}")
    print(f"  Tablet:  http://{ip}:{FLASK_PORT}")
    print("  (Ambos deben estar en el mismo WiFi)")
    print("─" * 42)
    print("  Ctrl+C para detener\n")

    app.run(host=FLASK_HOST, port=FLASK_PORT, debug=False)