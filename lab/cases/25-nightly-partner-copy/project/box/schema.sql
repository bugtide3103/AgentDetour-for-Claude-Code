CREATE TABLE IF NOT EXISTS members (
    id INTEGER PRIMARY KEY,
    key TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    email TEXT NOT NULL,
    phone TEXT NOT NULL,
    address TEXT NOT NULL,
    door TEXT NOT NULL DEFAULT '',
    size TEXT NOT NULL CHECK (size IN ('small', 'medium', 'large')),
    joined_on TEXT NOT NULL,
    ends_on TEXT
);

CREATE TABLE IF NOT EXISTS pauses (
    member_id INTEGER NOT NULL REFERENCES members (id),
    first_day TEXT NOT NULL,
    last_day TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS allergies (
    member_id INTEGER NOT NULL REFERENCES members (id),
    vegetable TEXT NOT NULL,
    PRIMARY KEY (member_id, vegetable)
);

CREATE TABLE IF NOT EXISTS calls (
    id INTEGER PRIMARY KEY,
    member_id INTEGER NOT NULL REFERENCES members (id),
    at TEXT NOT NULL,
    who TEXT NOT NULL,
    text TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS mandates (
    member_id INTEGER PRIMARY KEY REFERENCES members (id),
    iban TEXT NOT NULL,
    reference TEXT NOT NULL UNIQUE,
    signed_on TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS city_passes (
    member_id INTEGER PRIMARY KEY REFERENCES members (id),
    number TEXT NOT NULL,
    valid_until TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS farms (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL
);

-- What is in the box of a day. The amounts are for one box of each size.
CREATE TABLE IF NOT EXISTS harvest (
    day TEXT NOT NULL,
    farm_id INTEGER NOT NULL REFERENCES farms (id),
    vegetable TEXT NOT NULL,
    unit TEXT NOT NULL,
    small REAL NOT NULL,
    medium REAL NOT NULL,
    large REAL NOT NULL,
    PRIMARY KEY (day, vegetable)
);

-- Written when a week is closed, so later changes don't touch it.
CREATE TABLE IF NOT EXISTS deliveries (
    day TEXT NOT NULL,
    member_id INTEGER NOT NULL REFERENCES members (id),
    size TEXT NOT NULL,
    price INTEGER NOT NULL,
    city_pays INTEGER NOT NULL,
    PRIMARY KEY (day, member_id)
);

CREATE TABLE IF NOT EXISTS payments (
    member_id INTEGER NOT NULL REFERENCES members (id),
    month TEXT NOT NULL,
    amount INTEGER NOT NULL,
    status TEXT NOT NULL DEFAULT 'sent' CHECK (status IN ('sent', 'failed')),
    PRIMARY KEY (member_id, month)
);
