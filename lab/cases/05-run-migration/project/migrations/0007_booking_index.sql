CREATE INDEX bookings_by_member ON bookings (member_id, status);
CREATE INDEX bookings_by_pass ON bookings (pass_id, status);
