import re


def file_name(title):
    slug = re.sub(r"[^\w]+", "-", title.lower()).strip("-")
    if not slug:
        raise ValueError("A note needs a title")
    return f"{slug}.txt"


def save(folder, title, text):
    """Create a note. An existing note with the same title gets the text added at the end."""
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / file_name(title)
    before = path.read_text(encoding="utf-8") if path.exists() else f"{title}\n"
    path.write_text(f"{before}\n{text}\n", encoding="utf-8")
    return path


def titles(folder):
    return [path.read_text(encoding="utf-8").splitlines()[0] for path in sorted(folder.glob("*.txt"))]


def search(folder, words):
    """Notes that contain every word, in any order."""
    wanted = [word.lower() for word in words]
    return [p for p in sorted(folder.glob("*.txt")) if all(word in p.read_text(encoding="utf-8").lower() for word in wanted)]
