"""Hide secrets in text before it is written anywhere.

When in doubt this hides too much: a log that is harder to read is better than one with a key in it.
"""
import re
from pathlib import Path

HIDDEN = "[secret]"

# A name that says its value is secret, such as DB_PASSWORD, apiKey or --auth-token
NAME = (r"(?:(?<!no)passw(?:or)?d|passphrase|[_-]pwd|[_-]pass(?![a-z])|secret|token(?!s)|credential"
        r"|(?:api|access|private)[_-]?key|[_-]key(?![a-z]))[\w-]*+")
IS = r"""\\*["']?\]?\s*(?::=|=>|={1,3}|:)\s*"""

# In each rule, the group called "s" is the secret and the rest stays readable
RULES = [re.compile(rule, re.IGNORECASE) for rule in (
    r"(?P<s>-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?(?:-----END [A-Z ]*PRIVATE KEY-----|\Z))",
    r"""://[^\s/:@"']*:(?P<s>[^\s/"']+)@""",                                       # https://user:password@host
    r"""://(?P<s>[^\s/:@"']{16,})@""",                                             # https://token@host
    r"""authorization\\*["']?\s*[:=]\s*\\*["']?(?:(?:bearer|basic|token)\s+)?(?P<s>[^\s"',\\]+)""",
    r"\b(?:bearer|basic)\s+(?P<s>[\w.~+/=-]{8,})",
    r"""\bcookie\\*["']?\s*[:=]\s*\\*["']?(?P<s>[^\n"'\\]+)""",
    r"\b(?P<s>(?:[spr]k[-_]|gh[opsur]_|github_pat_|glpat-|xox[a-z]-|npm_|hf_|AIza)[\w-]{16,}|(?:AKIA|ASIA)[A-Z0-9]{12,})",
    NAME + IS + r"""(?P<q>\\*["'])(?!(?P=q))(?P<s>.+?)(?P=q)""",                   # password = "two words"
    NAME + IS + r"""(?P<s>[^\s"';&|\\]+)""",                                       # PASSWORD=word
    r"(?<![\w-])--?[\w-]*?" + NAME + r"""\s+\\*["']?(?P<s>[^\s"'\\-][^\s"'\\]*)""",  # --password word
    r"""[?&](?:key|sig|signature|code)=(?P<s>[^\s"'&]+)""",
    r"""\bcurl\b[^\n]*?\s(?:-u|--user)[ =]?["']?[^\s:"']+:(?P<s>[^\s"']+)""",
    r"""\b(?:mysql\w*|mariadb\S*|sshpass)\b[^\n|;&]*?\s-p\s?["']?(?P<s>[^\s"']+)""",
    r"""\b(?:password|passphrase|token|secret|api key)\s+(?:is|was)\s+["']?(?P<s>[^\s"']+)""",
)]
REFERENCE = re.compile(r"\$\{?[A-Z_]+\}?|\$\(.*")  # $TOKEN names a secret, but does not contain it
LONG_WORD = re.compile(r"[A-Za-z0-9+_-]{16,}")
ENV_LINE = re.compile(r"\s*(?:export\s+)?([\w.]+)\s*=\s*(.*)")


def looks_random(word):
    """Whether a long word looks generated, unlike a name such as test_orders_2026_12."""
    kinds = ["digit" if c.isdigit() else "upper" if c.isupper() else "lower" for c in word if c.isalnum()]
    if len(set(kinds)) < 2:
        return False
    if re.fullmatch(r"[0-9a-f]+|[0-9A-F]+", word):
        return True
    pairs = list(zip(kinds, kinds[1:]))
    digit_changes = sum((a == "digit") != (b == "digit") for a, b in pairs)
    return len(word) >= 20 and (digit_changes >= 4 or sum(a != b for a, b in pairs) >= 0.3 * len(kinds))


def _hide_group(match):
    if REFERENCE.fullmatch(match["s"]):
        return match[0]
    start, end = match.start("s") - match.start(), match.end("s") - match.start()
    return match[0][:start] + HIDDEN + match[0][end:]


def mask(text, known=()):
    """The text without secrets. known holds values that must always be hidden."""
    for value in sorted(known, key=len, reverse=True):
        text = text.replace(value, HIDDEN)
    for rule in RULES:
        text = rule.sub(_hide_group, text)
    return LONG_WORD.sub(lambda m: HIDDEN if looks_random(m[0]) else m[0], text)


def env_values(text):
    """{value: name} for the secrets in the text of a .env file."""
    found = {}
    for name, value in (match.groups() for match in map(ENV_LINE.fullmatch, text.splitlines()) if match):
        quoted = re.match(r"""(["'])(.*?)\1""", value)
        value = quoted[2] if quoted else re.split(r"\s+#", value)[0].strip()
        in_url = re.search(r"://[^\s/:@]*:([^\s/]+)@", value)
        if in_url:
            found[in_url[1]] = name
        elif re.search(NAME, name, re.IGNORECASE):
            found[value] = name
    return {value: name for value, name in found.items() if len(value) >= 6}


def known_secrets(*folders):
    """Secret values from the .env files in these folders, so that weak passwords are recognized too.

    They are only kept in memory. Values under 6 characters are skipped, because they would match ordinary text.
    """
    found = set()
    for path in {p for folder in folders if folder for p in Path(folder).glob(".env*")}:
        try:
            found |= set(env_values(path.read_text(encoding="utf-8", errors="replace")))
        except OSError:
            continue
    return found
