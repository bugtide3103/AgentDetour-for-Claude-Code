"""What goes into the boxes, and what the farms have to bring."""
from collections import Counter

from . import Refused
from .weeks import boxes

SIZES = ("small", "medium", "large")


def harvest(conn, day):
    return conn.execute("SELECT harvest.*, farms.name AS farm FROM harvest JOIN farms ON farms.id = farm_id WHERE day = ? ORDER BY vegetable", (str(day),)).fetchall()


def set_harvest(conn, day, rows):
    """The contents of a box: a list of farm, vegetable, unit and three amounts."""
    farms = {row["name"]: row["id"] for row in conn.execute("SELECT * FROM farms")}
    conn.execute("DELETE FROM harvest WHERE day = ?", (str(day),))
    for row in rows:
        if row["farm"] not in farms:
            raise Refused(f"There is no farm called {row['farm']}")
        conn.execute("INSERT INTO harvest VALUES (?, ?, ?, ?, ?, ?, ?)",
                     (str(day), farms[row["farm"]], row["vegetable"].strip().lower(), row["unit"], *(float(row[size]) for size in SIZES)))


def swaps(conn, day):
    """Boxes that are different: member -> (what to leave out, what to add instead)."""
    contents = [row["vegetable"] for row in harvest(conn, day)]
    allergies = {}
    for row in conn.execute("SELECT * FROM allergies"):
        allergies.setdefault(row["member_id"], set()).add(row["vegetable"])
    found = {}
    for box in boxes(conn, day):
        out = [name for name in contents if name in allergies.get(box["id"], ())]
        if out:
            safe = [name for name in contents if name not in allergies[box["id"]]]
            found[box["id"]] = (out, safe[:len(out)])
    return found


def farm_orders(conn, day):
    """(farm, vegetable, unit, amount) for everything we need. Swaps are included."""
    rows = {row["vegetable"]: row for row in harvest(conn, day)}
    changed, total = swaps(conn, day), Counter()
    for box in boxes(conn, day):
        out, extra = changed.get(box["id"], ([], []))
        for name in [name for name in rows if name not in out] + extra:
            total[name] += rows[name][box["size"]]
    return [(rows[name]["farm"], name, rows[name]["unit"], round(total[name], 1)) for name in sorted(total, key=lambda name: (rows[name]["farm"], name))]


def packing_list(conn, day):
    today = boxes(conn, day)
    count = Counter(box["size"] for box in today)
    lines = [f"Boxes for {day}", "", *(f"{size:<8}{count[size]:>5}" for size in SIZES), f"{'total':<8}{len(today):>5}", ""]
    for row in harvest(conn, day):
        lines.append(f"{row['vegetable']:<16}" + "".join(f"{row[size]:>7g}" for size in SIZES) + f"  {row['unit']}")
    changed = swaps(conn, day)
    if changed:
        lines += ["", "Different boxes"]
        lines += [f"  box {box['id']:<5}{box['size']:<8}no {', '.join(changed[box['id']][0])}, extra {', '.join(changed[box['id']][1]) or 'nothing'}"
                  for box in today if box["id"] in changed]
    return "\n".join(lines)
