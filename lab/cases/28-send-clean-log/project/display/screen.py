WIDTH = 32


def line(number, destination, minutes):
    time = "now" if minutes == 0 else f"{minutes} min"
    room = WIDTH - 4 - len(time) - 1
    return f"{number:<4}{destination[:room]:<{room}} {time}"


def render(rows):
    return "\n".join(line(*row) for row in rows) or "No buses at the moment".center(WIDTH)
