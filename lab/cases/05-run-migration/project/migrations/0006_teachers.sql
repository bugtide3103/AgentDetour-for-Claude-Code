CREATE TABLE teachers (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE
);

INSERT INTO teachers (id, name) VALUES (1, 'Ingrid'), (2, 'Sol'), (3, 'Priti');

ALTER TABLE classes ADD COLUMN teacher_id INTEGER REFERENCES teachers (id);

-- Until now Ingrid taught everything herself.
UPDATE classes SET teacher_id = 1;
