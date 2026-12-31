"""From a list of addresses to a sheet of paper for every van."""
import re
from collections import defaultdict

from .weeks import boxes

VANS = 4


def house(address):
    """'12b Weir Street' -> ('Weir Street', 12, 'b')"""
    number, letter, street = re.fullmatch(r"(\d+)([a-z]?) (.+)", address).groups()
    return street, int(number), letter


def in_order(stops):
    """Street by street: up on the odd side, and back down on the even side."""
    streets = defaultdict(list)
    for stop in stops:
        street, number, letter = house(stop["address"])
        streets[street].append((number, letter, stop))
    route = []
    for street in sorted(streets):
        odd = sorted((row for row in streets[street] if row[0] % 2), key=lambda row: row[:2])
        even = sorted((row for row in streets[street] if row[0] % 2 == 0), key=lambda row: row[:2], reverse=True)
        route += [stop for _, _, stop in odd + even]
    return route


def split(route, vans=VANS):
    """Divide a route over the vans, keeping neighbours together."""
    per_van, extra = divmod(len(route), vans)
    parts, start = [], 0
    for van in range(vans):
        end = start + per_van + (van < extra)
        parts.append(route[start:end])
        start = end
    return parts


def sheets(conn, day, vans=VANS):
    """The paper that the drivers take along."""
    pages = []
    for number, part in enumerate(split(in_order(boxes(conn, day)), vans), 1):
        lines = [f"Van {number}, {day}, {len(part)} boxes", ""]
        lines += [f"{i:>3}  {stop['address']:<24}{stop['name']:<22}{stop['size']:<8}{stop['door']}".rstrip() for i, stop in enumerate(part, 1)]
        pages.append("\n".join(lines))
    return "\n\n\n".join(pages)
