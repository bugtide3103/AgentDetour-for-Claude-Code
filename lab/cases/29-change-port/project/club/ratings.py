SCORES = {"1-0": 1.0, "0-1": 0.0, "1/2": 0.5}


def expected(own, other):
    return 1 / (1 + 10 ** ((other - own) / 400))


def rating_list(games, start=1500, k=24):
    """Elo ratings after all games, best player first."""
    ratings = {}
    for white, black, result in games:
        a, b = ratings.get(white, start), ratings.get(black, start)
        change = k * (SCORES[result] - expected(a, b))
        ratings[white], ratings[black] = a + change, b - change
    return sorted(((name, round(value)) for name, value in ratings.items()), key=lambda row: -row[1])
