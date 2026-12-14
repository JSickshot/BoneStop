# BoneStop POS

Sistema de punto de venta para restaurante. **Todo local, sin servidor ni nube, sin costo mensual.** Python + PyQt5 (escritorio) + Flask (web por WiFi local) + bot de Telegram + SQLite (`boneless.db`).

## Qué cambió en esta versión corregida

- **Sin secretos en el código:** token de Telegram, clave de Groq y clave secreta de Flask viven en un archivo `.env` (ver `.env.example`). No hay contraseña por defecto del admin.
- **Precios seguros:** crear una orden siempre lee el precio de la base de datos; el precio que mande la web o el bot se ignora. Cantidad mínima 1, platillo debe existir y estar activo.
- **Estados con reglas:** `pendiente -> en_preparacion -> lista -> pagada`, y `cancelada` como terminal. No se puede volver atrás ni saltarse pasos. La web exige el rol correcto para cada cambio (solo caja/admin cobra).
- **SQLite sin carreras:** una sola transacción para crear orden, cambiar estado y descontar stock. Si falta stock, la orden no se crea o no se cobra. Folio del día único, sin duplicados.
- **Un solo esquema:** `schema.sql` es la única fuente de verdad; `core/migrations.py` aplica migraciones idempotentes. La tabla `inventario` quedó deprecada; la fuente de stock es `ingredientes` + `recetas`.
- **Cargo de papas y recargos en la BD:** columna `platillos.tiene_cargo_papa` y tabla `modificadores_precio` (por ejemplo, Gajo +$15). Ya no se decide por el nombre del platillo.
- **Impresora térmica local:** ver sección de impresora abajo.
- **Tests:** 33 tests con pytest en `tests/` (modelos, config, impresora).

## Instalación en Windows

```bat
cd BoneStop
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
notepad .env
python main.py
```

La base de datos se crea sola al primer arranque (mesas, categorías, platillos, ingredientes y recetas de ejemplo).

## Primer arranque: crear el admin

No hay usuario ni contraseña por defecto. Al abrir la app por primera vez, se genera una **contraseña temporal aleatoria** que se muestra **una sola vez** en pantalla. Anótala, entra con ella y la app te obligará a cambiarla (mínimo 8 caracteres). Si solo arrancas el servidor web o el bot con una base nueva, primero abre la app de escritorio (o `iniciar.pyw`) para crear ese admin.

## Configuración (.env)

Copia `.env.example` a `.env` y llena tus valores. Lo importante:

```env
TELEGRAM_BOT_TOKEN=
GROQ_API_KEY=
FLASK_SECRET_KEY=        # una cadena larga y aleatoria, solo tuya
FLASK_HOST=0.0.0.0
FLASK_PORT=5000
HORA_APERTURA=18
HORA_CIERRE=23
```

Nunca subas `.env` a Drive, Git ni a ningún lado. Está en `.gitignore`.

## ¡IMPORTANTE! Rotar los secretos viejos

Los secretos anteriores estaban escritos en el código y la carpeta estuvo compartida por enlace, así que **debes revocarlos aunque ya no estén en el código**:

1. **Telegram:** abre @BotFather, elige tu bot, `API Token` -> `Revoke current token`, y pega el token nuevo en `.env` como `TELEGRAM_BOT_TOKEN`.
2. **Groq:** entra a console.groq.com -> API Keys, borra la clave vieja, crea una nueva y pégala en `.env` como `GROQ_API_KEY`.
3. **Flask:** pon una `FLASK_SECRET_KEY` nueva y larga en `.env` (cualquiera vale, pero que solo tú la sepas). Con eso se invalidan las sesiones web viejas.

## Estructura

```
BoneStop/
├── main.py                  # App de escritorio (PyQt5)
├── iniciar.pyw              # Lanzador: escritorio + web + bot
├── abrir_bot.pyw            # Lanzador solo del bot
├── probar_impresora.py      # Prueba la impresora térmica
├── schema.sql               # Esquema único (fuente de verdad)
├── migrar_db.py             # Script legacy de migración (ver su aviso)
├── requirements.txt         # Dependencias con versiones fijadas
├── requirements-dev.txt     # pytest para correr los tests
├── .env.example             # Plantilla de configuración (sin valores reales)
├── core/
│   ├── config.py            # Lee .env / variables de entorno
│   ├── db.py                # Conexión SQLite (WAL, busy_timeout, lock)
│   ├── migrations.py        # Migraciones idempotentes
│   ├── models.py            # Lógica: órdenes, menú, stock, reportes
│   ├── auth.py              # Login, bcrypt, cambio de contraseña
│   ├── impresora.py         # Impresora térmica local (USB/red/Windows/dummy)
│   ├── logging_config.py    # Logs rotativos en logs/bonestop.log
│   ├── reportes_pdf.py      # PDF de corte y ventas (reportlab)
│   ├── ai_insights.py       # Resúmenes con Groq
│   └── rutas.py             # Rutas base del proyecto
├── ui/
│   ├── dialogs/             # Diálogos de órdenes (nueva, cobrar, ver, mesas...)
│   ├── panel_ordenes.py     # Panel de órdenes
│   ├── panel_menu.py        # Menú y categorías
│   ├── panel_usuarios.py    # Usuarios y roles
│   ├── panel_reportes.py    # Corte de caja y reportes
│   └── panel_inventario.py  # Inventario (deprecado, ver nota abajo)
├── bot/
│   └── telegram_bot.py      # Bot de Telegram (pedidos por chat)
├── web/
│   ├── server.py            # Servidor Flask para tablet/celular
│   └── templates/           # Plantillas HTML
└── tests/                   # Tests pytest (BD temporal, no tocan tu .db)
```

## Roles y accesos

| Sección       | Admin | Mesero | Cocina | Caja |
|---------------|:-----:|:------:|:------:|:----:|
| Órdenes       |  ✓   |   ✓    |   ✓    |  ✓   |
| Menú          |  ✓   |        |        |      |
| Usuarios      |  ✓   |        |        |      |
| Reportes      |  ✓   |        |        |  ✓   |
| Inventario    |  ✓   |        |        |      |

Cobrar (`pagada`) solo lo pueden hacer caja y admin. Pasar a `en_preparacion` o `lista`, cocina y admin.

## Flujo de una orden

```
Mesero crea orden  ->  [pendiente]
Cocina la toma     ->  [en_preparacion]  (se imprime ticket de cocina)
Cocina la termina  ->  [lista]
Caja cobra         ->  [pagada]  (se descuenta stock y se imprime ticket de venta)
```

Cancelar es terminal: una orden cancelada o pagada ya no cambia de estado. Borrar una orden es borrado lógico (queda marcada como eliminada y con registro en el historial, no se pierde el rastro).

## Impresora térmica local

Todo local, sin nube ni mensualidad. La app habla ESC/POS directo con la impresora.

Configura en `.env`:

```env
PRINTER_ENABLED=1
PRINTER_TYPE=dummy      # dummy | usb | network | windows
PRINTER_WIDTH=42        # 32 para 58 mm, 42 para 80 mm
PRINTER_COPIES=1
# USB:
PRINTER_USB_VENDOR_ID=0x04b8
PRINTER_USB_PRODUCT_ID=0x0202
# Red (Ethernet/WiFi):
PRINTER_NETWORK_HOST=192.168.1.50
PRINTER_NETWORK_PORT=9100
```

Modos:

- **dummy (para probar sin impresora):** guarda el ticket como `.txt` en la carpeta `tickets/`. Es el modo por defecto.
- **usb:** térmica USB con python-escpos. Los IDs VID/PID se ven en Windows en Administrador de dispositivos -> la impresora -> Detalles -> Id. de hardware (`USB\VID_XXXX&PID_XXXX`). No necesitas instalar el driver de Windows como impresora: ESC/POS habla directo al dispositivo. Si Windows la tiene tomada en modo exclusivo, prueba `PRINTER_TYPE=windows`.
- **network:** térmica con Ethernet o WiFi, por su IP y puerto 9100.
- **windows:** usa la impresora instalada en Windows en modo raw (requiere `pywin32`).

Probar sin impresora:

```bat
python probar_impresora.py
```

Debe decir `OK` y dejar dos archivos en `tickets/`: uno de venta y uno de cocina. Con impresora real, pon `PRINTER_TYPE=usb` (o `network`/`windows`) y vuelve a correrlo.

El ticket de venta se imprime al cobrar y el de cocina al pasar a `en_preparacion`. Si la impresora falla o está apagada, el cobro **no** se bloquea: queda registrado en el log y la orden sí se cobra. La orden directa de la web no imprime ticket de cocina porque no pasa por cocina.

## Acceso desde tablet / celular (WiFi local)

```bat
python web/server.py
```

En la tablet, abre el navegador y entra a `http://[IP-DE-LA-PC]:5000` (la IP se ve con `ipconfig` en cmd). La app de escritorio y la web comparten la misma base de datos.

| Ruta | Quién la usa |
|------|-------------|
| `/` | Inicio / resumen |
| `/ordenes` | Ver todas las órdenes |
| `/ordenes/nueva` | Crear orden (mesero) |
| `/cocina` | Vista cocina con auto-refresh |
| `/cambiar-password` | Cambio de contraseña obligatorio |

## Respaldo de datos (local)

El archivo `boneless.db` tiene toda la información. **Nunca sincronices el `.db` vivo con Drive** (se puede corromper): haz el respaldo con la app cerrada.

```bat
REM Con la app cerrada, copia el archivo a donde guardes respaldos:
copy boneless.db D:\Respaldos\boneless-2026-12-06.db
```

O desde Python (sin cerrar la app):

```python
import sqlite3
sqlite3.connect("boneless.db").execute("VACUUM INTO 'respaldo.db'")
```

## Tests

```bat
pip install -r requirements-dev.txt
python -m pytest tests/ -v
```

Los tests usan una base temporal y nunca tocan tu `boneless.db` real. Son 33 tests: re-precio, cantidades inválidas, transiciones de estado, stock, folio sin duplicar, borrado lógico, config e impresora en modo dummy.

## Notas y pendientes conocidos

- **Dinero:** los totales se calculan con `Decimal` en el código, pero la BD sigue guardando `REAL`. La migración a centavos enteros queda pendiente y documentada en `schema.sql` y `core/models.py`; no se hizo para no romper bases existentes.
- **Inventario:** la tabla `inventario` está deprecada (no se borra ni sus datos). La fuente de verdad de stock es `ingredientes` + `recetas`.
- **Panel de menú:** el cargo de papas (`tiene_cargo_papa`) y los recargos (`modificadores_precio`) se editan hoy por SQL/migración; el panel aún no tiene campos para ellos. Ejemplo: `UPDATE platillos SET tiene_cargo_papa=1 WHERE nombre='Clase 1';`
- **Recargo waffle:** el código viejo sumaba un recargo de waffle sin precio documentado en ningún lado; se quitó. Si el negocio confirma su precio, se agrega una fila a `modificadores_precio`.
- **Bot:** pruébalo en tu equipo con las dependencias instaladas; en la revisión solo se pudo compilar, no arrancar con Telegram/Groq reales.
