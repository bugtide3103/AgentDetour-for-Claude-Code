CREATE TABLE weekly_plan (
    id INTEGER PRIMARY KEY,
    weekday INTEGER NOT NULL CHECK (weekday BETWEEN 0 AND 6),  -- 0 is Monday
    time TEXT NOT NULL,
    title TEXT NOT NULL,
    minutes INTEGER NOT NULL,
    places INTEGER NOT NULL,
    teacher_id INTEGER NOT NULL REFERENCES teachers (id),
    UNIQUE (weekday, time)
);
