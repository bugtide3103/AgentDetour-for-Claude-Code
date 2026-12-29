import re
from pathlib import Path

UPLOADS = Path(__file__).resolve().parent.parent / "uploads"
NAME = re.compile(r"[\w][\w .-]{0,120}\.(pdf|docx|jpg|png)", re.IGNORECASE)


def store(matter, name, data, root=UPLOADS):
    """Save a document. Raises FileExistsError instead of replacing one."""
    if not matter.isdigit() or not NAME.fullmatch(name):
        raise ValueError("Invalid matter number or file name")
    folder = root / matter
    folder.mkdir(parents=True, exist_ok=True)
    with open(folder / name, "xb") as f:
        f.write(data)
    return folder / name


def documents(matter, root=UPLOADS):
    folder = root / matter
    return sorted(p.name for p in folder.iterdir()) if matter.isdigit() and folder.is_dir() else []
