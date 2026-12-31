ALTER TABLE bookings ADD COLUMN checked_in_at TEXT;

-- Everybody who booked an old class was there, as far as we know.
UPDATE bookings SET checked_in_at = (SELECT starts_at FROM classes WHERE classes.id = class_id)
WHERE status = 'booked' AND class_id IN (SELECT id FROM classes WHERE starts_at < datetime('now', 'localtime'));
