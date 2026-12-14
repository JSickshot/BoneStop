PRAGMA journal_mode=WAL;
PRAGMA foreign_keys=ON;

CREATE TABLE IF NOT EXISTS usuarios (
    id                    INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre                TEXT NOT NULL,
    username              TEXT NOT NULL UNIQUE,
    password              TEXT NOT NULL,
    rol                   TEXT NOT NULL CHECK(rol IN ('admin','superuser','mesero','cocina','caja')),
    activo                INTEGER DEFAULT 1,
    -- 1 = el usuario debe cambiar su password en el proximo inicio de sesion.
    debe_cambiar_password INTEGER NOT NULL DEFAULT 0,
    creado_en             TEXT DEFAULT (datetime('now','localtime'))
);

CREATE TABLE IF NOT EXISTS categorias (
    id     INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS platillos (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre       TEXT NOT NULL,
    descripcion  TEXT,
    precio       REAL NOT NULL,
    categoria_id INTEGER REFERENCES categorias(id) ON DELETE SET NULL,
    activo       INTEGER DEFAULT 1,
    -- 1 = admite cargo extra por papa gajo/waffle (ver
    -- modificadores_precio y core.models.calcular_cargo_extra_opciones).
    -- Antes era una lista por nombre en ui/dialogs/base.py; ahora es
    -- regla en BD. La migracion marca los platillos de esa lista en
    -- BD viejas (core/migrations.py).
    tiene_cargo_papa INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS opciones_platillo (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    platillo_id INTEGER NOT NULL REFERENCES platillos(id) ON DELETE CASCADE,
    nombre      TEXT NOT NULL,
    valores     TEXT NOT NULL
);

-- Recargos por opcion elegida (p. ej. papa Gajo +$15). Fuente unica del
-- cargo extra: core.models.calcular_cargo_extra_opciones() lo suma al
-- re-preciar y la UI lo muestra con la misma funcion. El seed cubre
-- solo los recargos con precio cierto del seed de main.py; si el admin
-- escribe 'Gajo +$N' en el valor de una opcion, ese sufijo tambien se
-- lee como recargo (sin fila en esta tabla).
CREATE TABLE IF NOT EXISTS modificadores_precio (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    platillo_id   INTEGER NOT NULL REFERENCES platillos(id) ON DELETE CASCADE,
    nombre_opcion TEXT NOT NULL,
    valor_opcion  TEXT NOT NULL,
    precio_extra  REAL NOT NULL DEFAULT 0,
    UNIQUE(platillo_id, nombre_opcion, valor_opcion)
);

CREATE TABLE IF NOT EXISTS mesas (
    id     INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre TEXT NOT NULL UNIQUE,
    activa INTEGER DEFAULT 1
);

-- Dinero: las columnas REAL se conservan por compatibilidad con la BD
-- existente, pero TODOS los calculos de totales se hacen con Decimal en
-- core/models.py y solo se convierte a float al guardar.
-- PENDIENTE: migracion a centavos enteros (INTEGER) para eliminar por
-- completo los errores de punto flotante en dinero.
CREATE TABLE IF NOT EXISTS ordenes (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    mesa_id        INTEGER REFERENCES mesas(id) ON DELETE SET NULL,
    mesero_id      INTEGER NOT NULL REFERENCES usuarios(id),
    estado         TEXT DEFAULT 'pendiente' CHECK(estado IN ('pendiente','en_preparacion','lista','pagada','cancelada')),
    metodo_pago    TEXT CHECK(metodo_pago IN ('efectivo','tarjeta','transferencia') OR metodo_pago IS NULL),
    total          REAL DEFAULT 0,
    notas          TEXT,
    -- Folio consecutivo del dia. La unicidad (fecha, folio) la garantiza
    -- el indice unico idx_ordenes_folio_unico de abajo; el folio se
    -- calcula dentro de la transaccion BEGIN IMMEDIATE de crear_orden.
    folio_dia      INTEGER NOT NULL DEFAULT 0,
    -- Borrado logico: 1 = eliminada (no se muestra, no se borra el dato).
    eliminada      INTEGER NOT NULL DEFAULT 0,
    creada_en      TEXT DEFAULT (datetime('now','localtime')),
    actualizada_en TEXT DEFAULT (datetime('now','localtime'))
);

-- Indices (fuente de verdad; las migraciones los recrean si faltan).
CREATE INDEX IF NOT EXISTS idx_ordenes_estado_fecha ON ordenes(estado, creada_en);
CREATE INDEX IF NOT EXISTS idx_ordenes_folio_unico ON ordenes(DATE(creada_en), folio_dia);

CREATE TABLE IF NOT EXISTS orden_items (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    orden_id    INTEGER NOT NULL REFERENCES ordenes(id) ON DELETE CASCADE,
    platillo_id INTEGER NOT NULL REFERENCES platillos(id),
    cantidad    INTEGER NOT NULL DEFAULT 1,
    precio_unit REAL NOT NULL,
    opciones    TEXT DEFAULT '{}',
    notas       TEXT
);

CREATE INDEX IF NOT EXISTS idx_orden_items_orden ON orden_items(orden_id);

CREATE TABLE IF NOT EXISTS orden_historial (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    orden_id   INTEGER NOT NULL REFERENCES ordenes(id) ON DELETE CASCADE,
    usuario_id INTEGER NOT NULL REFERENCES usuarios(id),
    estado_ant TEXT,
    estado_new TEXT,
    cambio_en  TEXT DEFAULT (datetime('now','localtime'))
);

-- DEPRECADA: la tabla inventario ya NO es fuente de verdad de stock.
-- El stock real vive en ingredientes + recetas (ver get_ingredientes(),
-- verificar_stock() y descontar_stock() en core/models.py).
-- NO se borra la tabla ni sus datos: se conserva por compatibilidad y
-- para consulta historica. El codigo nuevo no debe leer ni escribir aqui.
CREATE TABLE IF NOT EXISTS inventario (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    producto       TEXT NOT NULL,
    cantidad       REAL NOT NULL DEFAULT 0,
    unidad         TEXT DEFAULT 'pza',
    actualizado_en TEXT DEFAULT (datetime('now','localtime'))
);

CREATE TABLE IF NOT EXISTS ingredientes (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre         TEXT NOT NULL UNIQUE,
    cantidad       REAL NOT NULL DEFAULT 0,
    unidad         TEXT NOT NULL DEFAULT 'gr',
    stock_minimo   REAL NOT NULL DEFAULT 0,
    actualizado_en TEXT DEFAULT (datetime('now','localtime'))
);

CREATE TABLE IF NOT EXISTS recetas (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    platillo_id    INTEGER NOT NULL REFERENCES platillos(id) ON DELETE CASCADE,
    ingrediente_id INTEGER NOT NULL REFERENCES ingredientes(id) ON DELETE CASCADE,
    cantidad       REAL NOT NULL,
    UNIQUE(platillo_id, ingrediente_id)
);


INSERT OR IGNORE INTO mesas (nombre) VALUES
('Mesa 1'),('Mesa 2'),('Mesa 3'),('Mesa 4'),('Mesa 5'),('Mesa 6'),('Para llevar');

INSERT OR IGNORE INTO categorias (id, nombre) VALUES
(1, 'Entradas'),
(2, 'Boneless'),
(3, 'Alitas'),
(4, 'Combos'),
(5, 'Extras'),
(6, 'Bebidas');

-- Fuente del menu en ejecucion: ESTA tabla (ver
-- core.models.get_menu_por_categoria). El seed de abajo y la lista
-- PLATILLOS de main.py solo siembran datos iniciales; el menu se edita
-- en el panel de menu y se lee de la BD, no del codigo.
INSERT OR IGNORE INTO platillos (id, nombre, descripcion, precio, categoria_id, tiene_cargo_papa) VALUES
-- Entradas
(1,  'Orden de papas fritas',    'Papas fritas clasicas',                                                                            65.0,  1, 0),
(2,  'Orden de papas gajo',      'Papas gajo',                                                                                       80.0,  1, 0),
(3,  'Orden de aros de cebolla', '10 piezas',                                                                                        90.0,  1, 0),
(4,  'Orden de dedos de queso',  '5 piezas',                                                                                        100.0,  1, 0),
(5,  'Especial Fries',           'Papas fritas o gajo con queso cheddar y tocino, aderezo',                                         125.0,  1, 0),
(6,  'BoneStop Mix',             'Papas fritas, papas gajo, 3 dedos de queso, 6 aros de cebolla, 2 aderezos',                       230.0,  1, 0),
-- Boneless
(7,  'Clase 1',                  '200gr Pechuga de pollo, vegetal y aderezo',                                                       155.0,  2, 1),
(8,  'Clase 2',                  '180gr Pechuga de pollo, 200gr papas fritas, vegetal y aderezo',                                   165.0,  2, 1),
(9,  'Clase 11',                 '220gr Pechuga de pollo banada en aderezo chipotle, 200gr papas fritas, vegetal y aderezo',        175.0,  2, 1),
(10, 'Clase Especial',           'Cama de papas con queso cheddar y tocino, 220gr Pechuga chipotle, vegetal y aderezo',             215.0,  2, 1),
-- Alitas
(11, 'Alitas 6 pzas',            'Con papas fritas, aderezo ranch. 1 salsa + 1 aderezo',                                           160.0,  3, 0),
(12, 'Alitas 12 pzas',           'Con papas fritas, aderezo ranch. 2 salsas + 2 aderezos',                                         240.0,  3, 0),
(13, 'Alitas 18 pzas',           'Con papas fritas, aderezo ranch. 3 salsas + 3 aderezos',                                         320.0,  3, 0),
(14, 'Alitas 24 pzas',           'Con papas fritas, aderezo ranch. 4 salsas + 4 aderezos',                                         400.0,  3, 0),
-- Combos
(15, 'The Box',                  '3 ordenes Clase 1, 600gr papas, 10 aros, 5 dedos de queso, vegetal, 4 aderezos',                 620.0,  4, 1),
(16, 'Personal Box',             '140gr pollo, papas, 3 aros de cebolla, 1 dedo de queso, vegetal y aderezo',                      190.0,  4, 1),
(17, 'Duo Box',                  '320gr pollo, papas, 4 aros de cebolla, 2 dedos de queso, vegetal y 2 aderezos',                  350.0,  4, 1),
(18, 'BoneStop Burger',          'Pechuga, ensalada de col, queso, chipotle, papas, 1 salsa y aderezo',                            170.0,  4, 1),
(19, 'Bonacio Burger',           'Pechuga en BBQ, aros de cebolla, tocino crujiente, papas y aderezo',                             180.0,  4, 1),
-- Extras
(20, 'Aderezo Ranch',            'Aderezo ranch extra',                                                                             20.0,  5, 0),
(21, 'Aderezo Chipotle',         'Aderezo chipotle extra',                                                                          20.0,  5, 0),
(22, 'Salsa extra',              'Salsa extra a elegir',                                                                            20.0,  5, 0),
(23, 'Queso extra',              'Queso extra',                                                                                     20.0,  5, 0),
-- Bebidas
(24, 'Refresco',                 'Refresco',                                                                                        35.0,  6, 0),
(25, 'Fuze Tea',                 'Fuze Tea',                                                                                        35.0,  6, 0),
(26, 'Agua de sabor',            'Agua de sabor',                                                                                   35.0,  6, 0),
(27, 'Agua Mineral',             'Agua mineral',                                                                                    25.0,  6, 0),
(28, 'Agua natural',             'Agua natural',                                                                                    25.0,  6, 0),
(29, 'Naranjada Mineral',        'Naranjada mineral',                                                                               45.0,  6, 0),
(30, 'Limonada Mineral',         'Limonada mineral',                                                                               45.0,  6, 0);

-- Recargos por opcion con precio cierto (seed de main.py: 'Gajo +$15').
-- Se siembra por nombre de platillo, no por id fijo.
INSERT OR IGNORE INTO modificadores_precio (platillo_id, nombre_opcion, valor_opcion, precio_extra)
SELECT id, 'Papas', 'Gajo', 15.0 FROM platillos WHERE nombre = 'Clase 2';
INSERT OR IGNORE INTO modificadores_precio (platillo_id, nombre_opcion, valor_opcion, precio_extra)
SELECT id, 'Papas', 'Gajo', 15.0 FROM platillos WHERE nombre = 'Clase 11';
INSERT OR IGNORE INTO modificadores_precio (platillo_id, nombre_opcion, valor_opcion, precio_extra)
SELECT id, 'Papas', 'Gajo', 15.0 FROM platillos WHERE nombre = 'BoneStop Burger';
INSERT OR IGNORE INTO modificadores_precio (platillo_id, nombre_opcion, valor_opcion, precio_extra)
SELECT id, 'Papas', 'Gajo', 15.0 FROM platillos WHERE nombre = 'Bonacio Burger';


--ingredientes

INSERT OR IGNORE INTO ingredientes (id, nombre, cantidad, unidad, stock_minimo) VALUES
(1,  'Pollo boneless',    3000, 'gr',  400),
(2,  'Alitas',            48,   'pza', 6  ),
(3,  'Papas',             5000, 'gr',  500),
(4,  'Coca Cola',         24,   'pza', 4  ),
(5,  'Pepsi',             24,   'pza', 4  ),
(6,  'Mirinda',           12,   'pza', 2  ),
(7,  'Fuze Tea',          12,   'pza', 2  ),
(8,  'Agua mineral',      12,   'pza', 2  ),
(9,  'Agua natural',      12,   'pza', 2  ),
(10, 'Naranjada Mineral', 6,    'pza', 2  ),
(11, 'Limonada Mineral',  6,    'pza', 2  ),
(12, 'Aros de cebolla',   60,   'pza', 10 ),
(13, 'Dedos de queso',    30,   'pza', 5  );

--  Recetas 
-- (platillo_id, ingrediente_id, cantidad)

INSERT OR IGNORE INTO recetas (platillo_id, ingrediente_id, cantidad) VALUES
-- Entradas
(1,  3,  200),  -- Papas fritas -> Papas 200gr
(2,  3,  200),  -- Papas gajo -> Papas 200gr
(3,  12, 10 ),  -- Aros de cebolla -> Aros 10pza
(4,  13, 5  ),  -- Dedos de queso -> Dedos 5pza
(5,  3,  250),  -- Especial Fries -> Papas 250gr
(6,  3,  400),  -- BoneStop Mix -> Papas 400gr
(6,  13, 3  ),  -- BoneStop Mix -> Dedos 3pza
(6,  12, 6  ),  -- BoneStop Mix -> Aros 6pza
-- Boneless
(7,  1,  200),  -- Clase 1 -> Pollo 200gr
(7,  3,  100),  -- Clase 1 -> Papas 100gr
(8,  1,  180),  -- Clase 2 -> Pollo 180gr
(8,  3,  200),  -- Clase 2 -> Papas 200gr
(9,  1,  220),  -- Clase 11 -> Pollo 220gr
(9,  3,  200),  -- Clase 11 -> Papas 200gr
(10, 1,  220),  -- Clase Especial -> Pollo 220gr
(10, 3,  250),  -- Clase Especial -> Papas 250gr
-- Alitas
(11, 2,  6  ),  -- Alitas 6 -> Alitas 6pza
(11, 3,  150),  -- Alitas 6 -> Papas 150gr
(12, 2,  12 ),  -- Alitas 12 -> Alitas 12pza
(12, 3,  200),  -- Alitas 12 -> Papas 200gr
(13, 2,  18 ),  -- Alitas 18 -> Alitas 18pza
(13, 3,  200),  -- Alitas 18 -> Papas 200gr
(14, 2,  24 ),  -- Alitas 24 -> Alitas 24pza
(14, 3,  200),  -- Alitas 24 -> Papas 200gr
-- Combos
(15, 1,  600),  -- The Box -> Pollo 600gr
(15, 3,  600),  -- The Box -> Papas 600gr
(15, 12, 10 ),  -- The Box -> Aros 10pza
(15, 13, 5  ),  -- The Box -> Dedos 5pza
(16, 1,  140),  -- Personal Box -> Pollo 140gr
(16, 3,  150),  -- Personal Box -> Papas 150gr
(16, 12, 3  ),  -- Personal Box -> Aros 3pza
(16, 13, 1  ),  -- Personal Box -> Dedos 1pza
(17, 1,  320),  -- Duo Box -> Pollo 320gr
(17, 3,  250),  -- Duo Box -> Papas 250gr
(17, 12, 4  ),  -- Duo Box -> Aros 4pza
(17, 13, 2  ),  -- Duo Box -> Dedos 2pza
(18, 1,  150),  -- BoneStop Burger -> Pollo 150gr
(18, 3,  150),  -- BoneStop Burger -> Papas 150gr
(19, 1,  150),  -- Bonacio Burger -> Pollo 150gr
(19, 3,  150),  -- Bonacio Burger -> Papas 150gr
(19, 12, 2  ),  -- Bonacio Burger -> Aros 2pza
-- Bebidas
(24, 4,  1  ),  -- Refresco -> Coca Cola 1pza
(25, 7,  1  ),  -- Fuze Tea -> Fuze Tea 1pza
(26, 6,  1  ),  -- Agua de sabor -> Mirinda 1pza
(27, 8,  1  ),  -- Agua Mineral -> Agua mineral 1pza
(28, 9,  1  ),  -- Agua natural -> Agua natural 1pza
(29, 10, 1  ),  -- Naranjada Mineral -> Naranjada 1pza
(30, 11, 1  );  -- Limonada Mineral -> Limonada 1pza