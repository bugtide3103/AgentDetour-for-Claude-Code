CREATE TABLE waitlist (
    id INTEGER PRIMARY KEY,
    class_id INTEGER NOT NULL REFERENCES classes (id),
    member_id INTEGER NOT NULL REFERENCES members (id),
    joined_at TEXT NOT NULL,
    UNIQUE (class_id, member_id)
);

ALTER TABLE bookings ADD COLUMN from_waitlist INTEGER NOT NULL DEFAULT 0;
