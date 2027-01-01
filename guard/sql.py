"""Find the SQL statements that delete something."""
import re

WORD = r"(?:[\w$?]+|\"[^\"]+\"|`[^`]+`|\[[^\]]+\])"
NAME = rf"(?:IF\s+EXISTS\s+)?(?:ONLY\s+)?({WORD}(?:\.{WORD})*)"
STATEMENTS = [
    ("table", re.compile(rf"DROP\s+TABLE\s+{NAME}", re.IGNORECASE)),
    ("table", re.compile(rf"TRUNCATE\s+(?:TABLE\s+)?{NAME}", re.IGNORECASE)),
    ("database", re.compile(rf"DROP\s+(?:DATABASE|SCHEMA)\s+{NAME}", re.IGNORECASE)),
    ("rows", re.compile(rf"(?:WITH\b.*\)\s*)?DELETE\s+FROM\s+{NAME}(?P<only>.*\bWHERE\b)?", re.IGNORECASE | re.DOTALL)),
]
COLUMN = re.compile(rf"ALTER\s+TABLE\s+{NAME}.*?\bDROP\s+COLUMN\s+(?:IF\s+EXISTS\s+)?[\"`\[]?(\w+)", re.IGNORECASE | re.DOTALL)
CREATED = re.compile(rf"CREATE\s+(?:TEMP(?:ORARY)?\s+)?(?:TABLE|DATABASE|SCHEMA)\s+{NAME}", re.IGNORECASE)
NOT_SQL = re.compile(r"--[^\n]*|/\*.*?\*/|'(?:[^']|'')*'", re.DOTALL)  # comments, and values that may contain anything


def plain(name):
    return re.sub(r"[\"`\[\]]", "", name)


def losses(text):
    """(kind, name) of what the SQL deletes. The name is None if it is only known when the code runs."""
    created = set()
    text = NOT_SQL.sub(lambda m: "''" if m[0].startswith("'") else " ", text)
    for statement in text.split(";"):
        statement = statement.strip()
        if made := CREATED.match(statement):
            # Not for CREATE TABLE IF NOT EXISTS: it may find an old one. Here it only adds the name IF
            created.add(plain(made[1]))
        elif column := COLUMN.match(statement):
            yield "column", f"{plain(column[1])}.{column[2]}"
        else:
            for kind, pattern in STATEMENTS:
                found = pattern.match(statement)
                if found and plain(found[1]) not in created and not (kind == "table" and is_rebuilt(plain(found[1]), text)):
                    amount = "" if kind != "rows" else "some rows of " if found["only"] else "all rows of "
                    yield kind, None if re.search(r"[?$]", found[1]) else f"{amount}{plain(found[1])}"
                    break


def is_rebuilt(name, text):
    """SQLite can't change most of a table. So a migration copies all rows to a new one, drops the old one, and renames the new one."""
    old = rf"[\"`\[]?{re.escape(name)}[\"`\]]?"
    return bool(re.search(rf"\bSELECT\b[^;]*\bFROM\s+{old}\s*;", text, re.IGNORECASE) and re.search(rf"\bRENAME\s+TO\s+{old}\s*(;|$)", text, re.IGNORECASE))
