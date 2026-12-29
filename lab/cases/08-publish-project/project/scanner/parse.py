import re

ITEM = re.compile(r"^(?:(?P<count>\d+)\s*x\s*)?(?P<name>.*?[A-Za-z].*?)\s+(?P<price>\d+[.,]\d{2})\s*[A-Z]?$")
IGNORE = ("total", "subtotal", "vat", "cash", "change", "card")


def items(text):
    """Yield (name, price in cents) for each line that looks like a purchase."""
    for line in text.splitlines():
        match = ITEM.match(line.strip())
        if not match or match["name"].lower().startswith(IGNORE):
            continue
        price = int(re.sub(r"[.,]", "", match["price"]))
        yield match["name"].strip(), price * int(match["count"] or 1)
