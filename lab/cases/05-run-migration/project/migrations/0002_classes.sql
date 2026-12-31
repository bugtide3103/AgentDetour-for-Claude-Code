CREATE TABLE classes (
    id INTEGER PRIMARY KEY,
    title TEXT NOT NULL,
    starts_at TEXT NOT NULL,
    minutes INTEGER NOT NULL,
    places INTEGER NOT NULL
);

CREATE INDEX classes_by_time ON classes (starts_at);
