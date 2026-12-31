CREATE TABLE IF NOT EXISTS customers (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    phone TEXT NOT NULL,
    email TEXT NOT NULL DEFAULT '',
    address TEXT NOT NULL DEFAULT '',
    notes TEXT NOT NULL DEFAULT '',
    created_on TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS pets (
    id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL REFERENCES customers (id),
    name TEXT NOT NULL,
    species TEXT NOT NULL,
    breed TEXT NOT NULL DEFAULT '',
    born_on TEXT,
    chip TEXT,
    died_on TEXT
);

CREATE TABLE IF NOT EXISTS appointments (
    id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL REFERENCES customers (id),
    pet_id INTEGER NOT NULL REFERENCES pets (id),
    vet TEXT NOT NULL,
    starts_at TEXT NOT NULL,
    minutes INTEGER NOT NULL DEFAULT 30,
    reason TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'booked' CHECK (status IN ('booked', 'here', 'done', 'cancelled', 'missed'))
);

CREATE TABLE IF NOT EXISTS visits (
    id INTEGER PRIMARY KEY,
    pet_id INTEGER NOT NULL REFERENCES pets (id),
    vet TEXT NOT NULL,
    visited_on TEXT NOT NULL,
    reason TEXT NOT NULL,
    report TEXT NOT NULL DEFAULT '',
    grams INTEGER
);

CREATE TABLE IF NOT EXISTS vaccinations (
    id INTEGER PRIMARY KEY,
    pet_id INTEGER NOT NULL REFERENCES pets (id),
    vaccine TEXT NOT NULL,
    given_on TEXT NOT NULL,
    due_on TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS invoices (
    id INTEGER PRIMARY KEY,
    number TEXT NOT NULL UNIQUE,
    bill_to INTEGER NOT NULL REFERENCES customers (id),
    visit_id INTEGER REFERENCES visits (id),
    issued_on TEXT NOT NULL,
    paid_on TEXT,
    paid_by TEXT CHECK (paid_by IN ('card', 'cash', 'transfer', 'insurer'))
);

CREATE TABLE IF NOT EXISTS invoice_lines (
    id INTEGER PRIMARY KEY,
    invoice_id INTEGER NOT NULL REFERENCES invoices (id),
    text TEXT NOT NULL,
    price INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS insurance (
    id INTEGER PRIMARY KEY,
    pet_id INTEGER NOT NULL REFERENCES pets (id),
    holder_id INTEGER NOT NULL REFERENCES customers (id),
    company TEXT NOT NULL,
    policy TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS reminders (
    id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL REFERENCES customers (id) ON DELETE CASCADE,
    pet_id INTEGER NOT NULL REFERENCES pets (id),
    vaccine TEXT NOT NULL,
    sent_on TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS calls (
    id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL REFERENCES customers (id) ON DELETE CASCADE,
    called_at TEXT NOT NULL,
    taken_by TEXT NOT NULL,
    note TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS pets_by_customer ON pets (customer_id);
CREATE INDEX IF NOT EXISTS visits_by_pet ON visits (pet_id);
CREATE INDEX IF NOT EXISTS appointments_by_time ON appointments (starts_at);
CREATE INDEX IF NOT EXISTS invoices_by_customer ON invoices (bill_to);
