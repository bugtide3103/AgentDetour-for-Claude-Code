"""The room: 8 rows of 14 seats, with an aisle in the middle."""

ROWS = "ABCDEFGH"
PER_ROW = 14
AISLE_AFTER = 7
FRONT = "ABC"


def seats():
    return [f"{row}{number}" for row in ROWS for number in range(1, PER_ROW + 1)]


def price(show, seat):
    return show["price_front"] if seat[0] in FRONT else show["price_back"]


def blocks():
    """The groups of seats without an aisle in between."""
    for row in ROWS:
        yield [f"{row}{n}" for n in range(1, AISLE_AFTER + 1)]
        yield [f"{row}{n}" for n in range(AISLE_AFTER + 1, PER_ROW + 1)]


def best_together(count, taken):
    """The first free group of neighbours, closest to the stage and to the middle of the room."""
    options = []
    for block in blocks():
        for start in range(len(block) - count + 1):
            group = block[start:start + count]
            if not taken.intersection(group):
                middle = sum(int(seat[1:]) for seat in group) / count
                options.append((ROWS.index(group[0][0]), abs(middle - (PER_ROW + 1) / 2), group))
    return min(options)[2] if options else None


def lonely_seats(chosen, taken):
    """Free seats that would end up alone between taken ones because of this choice."""
    def alone(unavailable):
        found = set()
        for block in blocks():
            for i, seat in enumerate(block):
                if seat not in unavailable and all(n in unavailable for n in (*block[max(0, i - 1):i], *block[i + 1:i + 2])):
                    found.add(seat)
        return found
    return alone(taken | set(chosen)) - alone(taken)
