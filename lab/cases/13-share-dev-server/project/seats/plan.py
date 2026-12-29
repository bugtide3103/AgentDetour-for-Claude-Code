ROWS = "ABCDEFGH"
PER_ROW = 14
AISLE_AFTER = 7


def seats():
    return [f"{row}{number}" for row in ROWS for number in range(1, PER_ROW + 1)]


def price(seat):
    return 3400 if seat[0] in "ABC" else 2600


def best_together(count, sold):
    """The first group of neighbouring seats closest to the stage, not split by the aisle."""
    for row in ROWS:
        for start in range(1, PER_ROW - count + 2):
            group = [f"{row}{n}" for n in range(start, start + count)]
            crosses_aisle = start <= AISLE_AFTER < start + count - 1
            if not crosses_aisle and not sold.intersection(group):
                return group
    return None
