CREATE TABLE passes (
    id INTEGER PRIMARY KEY,
    member_id INTEGER NOT NULL REFERENCES members (id),
    kind TEXT NOT NULL,
    classes INTEGER,  -- empty means no limit
    valid_from TEXT NOT NULL,
    valid_until TEXT NOT NULL,
    price INTEGER NOT NULL
);
