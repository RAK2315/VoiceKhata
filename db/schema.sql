CREATE TABLE IF NOT EXISTS entries (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    date        TEXT    NOT NULL,
    type        TEXT    NOT NULL CHECK(type IN ('income','expense')),
    item        TEXT    NOT NULL,
    quantity    REAL,
    unit        TEXT,
    amount      REAL    NOT NULL,
    category    TEXT    NOT NULL,
    source      TEXT    DEFAULT 'voice',
    raw_text    TEXT,
    created_at  TEXT    DEFAULT (datetime('now','localtime'))
);

CREATE TABLE IF NOT EXISTS vendors (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT    NOT NULL,
    phone       TEXT,
    created_at  TEXT    DEFAULT (datetime('now','localtime'))
);

CREATE TABLE IF NOT EXISTS coop_splits (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    entry_id    INTEGER REFERENCES entries(id),
    vendor_name TEXT    NOT NULL,
    share_amount REAL   NOT NULL,
    paid        INTEGER DEFAULT 0
);
