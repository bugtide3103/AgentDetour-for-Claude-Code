CREATE TABLE bookings (
    id INTEGER PRIMARY KEY,
    class_id INTEGER NOT NULL REFERENCES classes (id),
    member_id INTEGER NOT NULL REFERENCES members (id),
    pass_id INTEGER NOT NULL REFERENCES passes (id),
    status TEXT NOT NULL DEFAULT 'booked' CHECK (status IN ('booked', 'cancelled', 'late')),
    booked_at TEXT NOT NULL,
    UNIQUE (class_id, member_id)
);
