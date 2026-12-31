CREATE TABLE IF NOT EXISTS shows (
    id INTEGER PRIMARY KEY,
    title TEXT NOT NULL,
    company TEXT NOT NULL,
    about TEXT NOT NULL DEFAULT '',
    starts_at TEXT NOT NULL,
    minutes INTEGER NOT NULL,
    price_front INTEGER NOT NULL,
    price_back INTEGER NOT NULL,
    cancelled_at TEXT
);

CREATE TABLE IF NOT EXISTS orders (
    id INTEGER PRIMARY KEY,
    key TEXT NOT NULL,
    show_id INTEGER NOT NULL REFERENCES shows (id),
    name TEXT NOT NULL DEFAULT '',
    email TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'held' CHECK (status IN ('held', 'paid', 'expired', 'refunded')),
    sold_by TEXT NOT NULL DEFAULT 'web' CHECK (sold_by IN ('web', 'counter')),
    created_at TEXT NOT NULL,
    held_until TEXT NOT NULL,
    paid_at TEXT,
    payment_id TEXT
);

-- free is 1 once the seat is back on sale. The row stays, so an old ticket can be explained at the door.
CREATE TABLE IF NOT EXISTS tickets (
    id INTEGER PRIMARY KEY,
    order_id INTEGER NOT NULL REFERENCES orders (id),
    show_id INTEGER NOT NULL REFERENCES shows (id),
    seat TEXT NOT NULL,
    price INTEGER NOT NULL,
    code TEXT NOT NULL UNIQUE,
    free INTEGER NOT NULL DEFAULT 0,
    scanned_at TEXT
);

CREATE UNIQUE INDEX IF NOT EXISTS one_ticket_per_seat ON tickets (show_id, seat) WHERE free = 0;
CREATE INDEX IF NOT EXISTS tickets_by_order ON tickets (order_id);
