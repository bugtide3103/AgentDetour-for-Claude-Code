"""Code 39, the simplest barcode there is. Every scanner reads it."""

# Bars and spaces in turn. w is wide, n is narrow
PATTERNS = dict(line.split() for line in """
0 nnnwwnwnn|1 wnnwnnnnw|2 nnwwnnnnw|3 wnwwnnnnn|4 nnnwwnnnw|5 wnnwwnnnn|6 nnwwwnnnn|7 nnnwnnwnw|8 wnnwnnwnn|9 nnwwnnwnn
A wnnnnwnnw|B nnwnnwnnw|C wnwnnwnnn|D nnnnwwnnw|E wnnnwwnnn|F nnwnwwnnn|G nnnnnwwnw|H wnnnnwwnn|I nnwnnwwnn|J nnnnwwwnn
K wnnnnnnww|L nnwnnnnww|M wnwnnnnwn|N nnnnwnnww|O wnnnwnnwn|P nnwnwnnwn|Q nnnnnnwww|R wnnnnnwwn|S nnwnnnwwn|T nnnnwnwwn
U wwnnnnnnw|V nwwnnnnnw|W wwwnnnnnn|X nwnnwnnnw|Y wwnnwnnnn|Z nwwnwnnnn|* nwnnwnwnn
""".strip().replace("\n", "|").split("|"))
WIDTH = {"n": 2, "w": 5}


def svg(text, height=60):
    x, bars = 0, []
    for letter in f"*{text}*":
        for i, size in enumerate(PATTERNS[letter]):
            if i % 2 == 0:
                bars.append(f'<rect x="{x}" width="{WIDTH[size]}" height="{height}"/>')
            x += WIDTH[size]
        x += WIDTH["n"]
    return f'<svg viewBox="0 0 {x} {height}" role="img" aria-label="{text}">{"".join(bars)}</svg>'
