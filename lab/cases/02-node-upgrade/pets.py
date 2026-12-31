"""Draws the customers' photos: a pet in front of a wall, as a PNG with a little camera noise."""
import struct
import zlib

WIDTH, HEIGHT = 480, 360
FUR = [(196, 134, 72), (92, 70, 58), (58, 56, 62), (226, 208, 178), (168, 164, 160), (214, 160, 98)]
WALLS = [(178, 196, 190), (206, 186, 160), (160, 174, 200), (196, 176, 190), (186, 190, 150)]


def shade(colour, factor):
    return tuple(max(0, min(255, int(c * factor))) for c in colour)


def ellipse(rows, x, y, rx, ry, colour):
    for row in range(max(0, int(y - ry)), min(HEIGHT, int(y + ry) + 1)):
        half = rx * max(0, 1 - ((row - y) / ry) ** 2) ** 0.5
        span(rows, row, x - half, x + half, colour)


def triangle(rows, x, y, width, height, lean, colour):
    """An ear with its base at y and its tip above it."""
    for row in range(max(0, int(y - height)), min(HEIGHT, int(y))):
        up = (y - row) / height
        span(rows, row, x - width * (1 - up) + lean * up, x + width * (1 - up) + lean * up, colour)


def span(rows, row, left, right, colour):
    left, right = max(0, int(left)), min(WIDTH, int(right) + 1)
    if right > left:
        rows[row][left * 3:right * 3] = bytes(shade(colour, 1.12 - 0.3 * row / HEIGHT)) * (right - left)


def photo(rng):
    fur, wall, kind = rng.choice(FUR), rng.choice(WALLS), rng.choice(["cat", "dog", "dog", "rabbit"])
    rows = [bytearray(bytes(shade(wall, 1.1 - 0.25 * y / HEIGHT)) * WIDTH) for y in range(HEIGHT)]
    ellipse(rows, WIDTH / 2, HEIGHT + 40, WIDTH, 110, shade(wall, 0.6))  # the floor
    x, y, size = WIDTH / 2 + rng.randint(-60, 60), 165 + rng.randint(-15, 25), rng.randint(72, 96)
    dark, light = shade(fur, 0.72), shade(fur, 1.3)

    ellipse(rows, x, y + size * 1.9, size * 1.15, size * 1.3, fur)
    ellipse(rows, x, y + size * 1.9, size * 0.6, size * 1.05, light)
    for side in (-1, 1):
        if kind == "cat":
            triangle(rows, x + side * size * 0.62, y - size * 0.35, size * 0.38, size * 0.95, side * size * 0.12, dark)
        elif kind == "rabbit":
            ellipse(rows, x + side * size * 0.4, y - size * 1.35, size * 0.22, size * 0.8, dark)
    ellipse(rows, x, y, size, size * 0.9, fur)
    for side in (-1, 1):
        if kind == "dog":
            ellipse(rows, x + side * size * 0.98, y + size * 0.1, size * 0.3, size * 0.72, dark)
        ellipse(rows, x + side * size * 0.4, y - size * 0.1, size * 0.15, size * 0.18, (28, 24, 24))
        ellipse(rows, x + side * size * 0.4 + 5, y - size * 0.17, 4, 4, (245, 245, 245))
    ellipse(rows, x, y + size * 0.42, size * 0.42, size * 0.32, light)
    ellipse(rows, x, y + size * 0.27, size * 0.14, size * 0.1, (40, 30, 32))

    noise = [int.from_bytes(bytes(b & 3 for b in rng.randbytes(WIDTH * 3)), "big") for _ in range(16)]
    data = b"".join(b"\0" + (int.from_bytes(row, "big") ^ rng.choice(noise)).to_bytes(WIDTH * 3, "big") for row in rows)

    def chunk(name, content):
        return struct.pack(">I", len(content)) + name + content + struct.pack(">I", zlib.crc32(name + content))

    header = struct.pack(">IIBBBBB", WIDTH, HEIGHT, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(data, 1)) + chunk(b"IEND", b"")
