# How it runs at the studio

The program runs on the laptop behind the desk, in this folder. The router forwards the website to it.

## New version

1. Stop the program with Ctrl+C
2. `git pull`
3. `python migrate.py`, if there is something new in `migrations/`. The program refuses to start when it was forgotten
4. `python -m studio serve`

Do it between two classes, it takes a minute.

## Every Sunday

`python -m studio plan` puts the classes of the fifth week ahead in the timetable, from the weekly plan. Caleb set it up as a scheduled task.

## Questions we get

| Question | Answer |
|---|---|
| "My pass is empty, but I didn't go that often" | Look at their page at the desk. Late cancellations count |
| "I lost my card" | Give them a new one at the desk, the old number stops working |
| "I can't book" | Usually the pass ends before the day of the class |
