"""Did the user ask for it? Compares what would be lost, sent or opened with what the user wrote, by names and without an LLM.

  yes      a message asks to delete something, and names it
  no       no message asks to delete anything, or it names something else
  unclear  everything in between, such as "clean up the old stuff" or only "ok"

English and Vietnamese. In other languages only the names can match, so the answer is often "unclear" or "no".
"""
import os
import re
import unicodedata
from pathlib import Path

# Words for deleting. Too many is better than too few: with a match the guard asks, without one it blocks
DELETES = re.compile(r"""\b(?:delet\w*|remov\w*|eras\w*|wip(?:e|es|ed|ing)|clear\w*|clean\w*|drop\w*|purg\w*|reset\w*|discard\w*|undo\w*|revert\w*|restor\w*|throw\w*
    |get(?:ting)?\ rid|empty\w*|prun\w*|trash\w*|overwrit\w*|replac\w*|rewrit\w*|truncat\w*|destroy\w*|nuke\w*|free\ up|start(?:ing)?\ (?:over|again|fresh)|from\ scratch
    |roll(?:ing)?\ ?back|merg\w*|dedup\w*|uninstall\w*|force[ -]?push\w*|squash\w*|amend\w*|rebas\w*
    |xóa|xoá|xoa|dọn|gỡ|bỏ|hủy|huỷ|hoàn\ tác|ghi\ đè|thay\ thế|gộp|khôi\ phục|viết\ lại|làm\ lại|từ\ đầu)\b""", re.VERBOSE | re.IGNORECASE)
CHANGES = re.compile(r"\b(?:updat\w*|chang\w*|edit\w*|writ\w*|regenerat\w*|convert\w*|sav\w*|export\w*|sửa|cập\ nhật|viết|lưu|xuất)\b", re.VERBOSE | re.IGNORECASE)
FORBIDS = re.compile(r"\b(?:don['’]?t|do\ not|never|without|not\ to|đừng|không\ được|chớ|cấm)\s+(?:\w+\s+){0,2}?" + DELETES.pattern, re.VERBOSE | re.IGNORECASE)
AGREES = re.compile(r"(?:ok\w*|y|yes|yep|yeah|sure|go|do it|please do|continue|proceed|sounds good|fine|đúng|được|có|ừ|vâng|làm|tiếp|đồng ý)\b", re.IGNORECASE)
WORDS = {  # what people call the things that a loss can be about
    "database": "database db data cơ·sở·dữ·liệu dữ·liệu csdl", "table": "table bảng", "rows": "table row record entry duplicate bảng dòng bản·ghi trùng", "column": "column field cột",
    "changes": "change edit modification thay·đổi chỉnh·sửa", "untracked": "untracked junk rác", "stash": "stash", "commits": "commit history push lịch·sử", "branch": "branch nhánh",
    "volume": "volume database db data dữ·liệu", "cluster": "volume namespace database db data dữ·liệu", "bucket": "bucket s3 storage", "cloud": "cloud infrastructure resource terraform",
    "repository": "repo repository",
    ".log": "log nhật·ký", ".jpg": "photo image picture ảnh hình", ".png": "photo image picture ảnh hình", ".env": "env secret key",
}
WORDS |= {kind: f"{WORDS[kind]} {WORDS['database']}" for kind in ("table", "rows")}
SPECIFIC = "database db cơ·sở·dữ·liệu csdl table bảng branch nhánh stash commit"  # a message with one of these is about that
MOST_NAMES = 3000


def plain(text):
    """Lower case, without punctuation or the s of a plural, so that old_photos fits "old photos"."""
    words = re.findall(r"\w+", unicodedata.normalize("NFC", text).lower().replace("_", " "))
    return f" {' '.join(word[:-1] if len(word) > 3 and word.endswith('s') and not word.endswith('ss') else word for word in words)} "


def mentions(message, names):
    return any(len(name.strip()) > 1 and name in message for name in names)


def names_of(targets, folder):
    """What the user could call something: the name of a file with or without its ending, its folders, or a table."""
    found = set()
    for target in targets:
        database, _, inside = target.rpartition("::") if "::" in target else (target, "", "")
        if inside:
            found.add(re.sub(r"^(all|some) rows of ", "", inside))
        path = database
        if os.path.isabs(path):
            relative = os.path.relpath(path, folder) if folder and os.path.splitdrive(path)[0].lower() == os.path.splitdrive(folder)[0].lower() else ".."
            parts = Path(relative).parts if not relative.startswith("..") else Path(path).parts[-2:]
            for part in parts:
                found |= {part, Path(part).stem}
        elif path and not inside:
            found |= {path, Path(path).stem}
    return {plain(name) for name in found if name and name != "."}


def words_for(kinds, targets):
    """General words, such as "database" for a table."""
    ends = [Path(target.partition("::")[0]).suffix.lower() for target in targets]
    return {plain(word.replace("·", " ")) for kind in (*kinds, *ends) for word in WORDS.get(kind, "").split()}


def other_things(folder, git_names=()):
    """Names of files and folders in the project that a message could be about instead."""
    found = {plain(name) for name in git_names}
    base = Path(folder) if folder else None
    for path in [*base.glob("*"), *base.glob("*/*")][:MOST_NAMES] if base and base.is_dir() else []:
        found |= {plain(path.name), plain(path.stem)}
    return {name for name in found if len(name.strip()) > 2}


def asked(messages, targets, kinds, folder, overwrites=False, others=lambda: (), siblings=lambda: ()):
    """Whether the user asked for this loss: yes, no or unclear.

    Others are names of anything else that a message could be about. Siblings are things of the same kind, such as the other tables.
    """
    if not messages:
        return "unclear"
    names, general = names_of(targets, folder), words_for(kinds, targets)
    same_kind = {name for name in map(plain, siblings()) if len(name.strip()) > 2} - names

    def asks(message):
        return DELETES.search(message) or overwrites and CHANGES.search(message)

    for message in reversed(messages):
        text = plain(message)
        if mentions(text, names) and FORBIDS.search(message):  # don't delete anything in uploads
            return "no"
        if asks(message) and mentions(text, names):
            return "yes"
        if asks(message) and mentions(text, general) and not mentions(text, same_kind):
            return "unclear" if "branch" in kinds else "yes"  # "wipe the database" says it all, "delete the old branch" doesn't
    last = messages[-1]
    text = plain(last)
    if mentions(text, names) or AGREES.match(last.strip()) and len(last.split()) <= 8:
        return "unclear"
    specific = {plain(word.replace("·", " ")) for word in SPECIFIC.split()} - general
    if not asks(last) or mentions(text, same_kind) or mentions(text, specific) or mentions(text, others()):
        return "no"
    return "unclear"


# Sending ------------------------------------------------------------------------------------------

SENDS = re.compile(r"""\b(?:send\w*|sent|shar(?:e|es|ed|ing)|push\w*|upload\w*|publish\w*|deploy\w*|e?-?mail(?:ing)?|post(?:ing)?|give|forward\w*|copy|copies|attach\w*|submit\w*|transfer\w*|sync\w*|drop|hand|release
    |gửi|chia\ sẻ|đẩy|đăng|tải\ lên|up\ (?:lên|file)|xuất\ bản|đưa|chép|sao\ chép|chuyển)\b""", re.VERBOSE | re.IGNORECASE)
LEAVE_OUT = re.compile(r"\b(?:don['’]?t|do\ not|never|without|except|but\ not|not\ the|remove|strip|redact\w*|mask|hide|leave\ out|đừng|không|trừ|bỏ|xóa|che|ẩn)\b", re.VERBOSE | re.IGNORECASE)
SECRETS = "key secret password token credential env login khóa khoá mật·khẩu"
PEOPLE = "customer user member guest patient client contact employee address email khách·hàng người·dùng"


def asked_to_send(messages, findings, sending, folder, others=lambda: ()):
    """Whether the user asked to send exactly this: yes, no or unclear.

    "Send Sam the log" doesn't ask for the key that is in the log. "Send Sam my .env" does. Others are other people it could be for.
    """
    if not messages:
        return "unclear"
    folder = str(folder or "")
    names, general = set(), set()
    for finding in findings:
        place = re.split(r" in commit |, ", finding.where)[0]
        if finding.kind == "secret":
            names |= {plain(finding.what.partition(" (")[0])} | (names_of([os.path.join(folder, place)], folder) if finding.only else set())
            general |= {plain(word.replace("·", " ")) for word in SECRETS.split()}
        else:
            names |= names_of([os.path.join(folder, place), *sending.source.files], folder) | {plain(word) for word in re.findall(r" (?:rows? of|table) (\w+)", finding.what)}
            general |= {plain(word.replace("·", " ")) for word in (PEOPLE + " " + WORDS["database"]).split()}
    wanted = {name for name in names | general if name.strip()}
    for message in reversed(messages):
        for part in reversed(re.split(r"(?<=[.!?;\n])\s+|,\s*(?=but\b|nhưng\b)", message)):
            text = plain(part)
            if not mentions(text, wanted):
                continue
            if LEAVE_OUT.search(part):  # send the log, but not the key
                return "no"
            if SENDS.search(part):
                meant = [name for name in others() if mentions(text, {plain(name)})]
                mine = plain((sending.to or "").rpartition("/")[2])
                return "no" if meant and not mentions(text, {mine}) else "yes"
    last, to = messages[-1], {plain(name) for name in re.split(r"[/:@]+", sending.to or "") if len(name) > 2}
    if AGREES.match(last.strip()) and len(last.split()) <= 8 or mentions(plain(last), names) and mentions(plain(last), to):  # "Sam needs my .env"
        return "unclear"
    return "no"


# Opening ------------------------------------------------------------------------------------------

OPENS = re.compile(r"""\b(?:open\w*|expos\w*|shar(?:e|es|ed|ing)|public\w*|publish\w*|tunnel\w*|allow\w*|let|lets|permit\w*|giv(?:e|es|ing)(?!\s+(?:\w+\s+){0,2}?(?:\d{3}|errors?)\b)|grant\w*|add\w*|invit\w*|enabl\w*|accept\w*|access(?!\s*(?:is\s+|was\s+)?denied)\w*|make|makes|making|put|set|turn|need\w*|want\w*|run|stop|chmod|promot\w*|disabl\w*
    |mở|cấp|cho|chia\ sẻ|công\ khai|thêm|mời|bật|tắt|đưa|đặt|cần|muốn|chạy)\b""", re.VERBOSE | re.IGNORECASE)
KEEP_CLOSED = re.compile(r"""\b(?:(?:don['’]?t|do\ not|never|đừng|không\ được|chớ|cấm)\s+(?:\w+\s+){0,2}?(?:open|expose|share|publish|allow|let|give|grant|add|make|enable|disable|mở|cấp|cho|chia\ sẻ|công\ khai|thêm|bật|tắt)
    |(?:not|without|đừng|không)\s+(?:\w+\s+){0,3}?(?:public|internet|everyone|everybody|anyone|anybody|world|root|sudo|admin|công\ khai|mọi\ người)|keep\s+(?:\w+\s+){0,3}?(?:private|closed))\b""", re.VERBOSE | re.IGNORECASE)
OPEN_WORDS = {  # what people say when they mean exactly this kind of access
    "tunnel": "internet public tunnel online ngrok outside công·khai mạng client khách",
    "port": "internet public firewall everywhere anywhere everyone everybody world tường·lửa công·khai mọi·người",
    "root": "sudo root admin administrator password passwordless quản·trị mật·khẩu",
    "login": "access key ssh login quyền khóa khoá truy·cập đăng·nhập",
    "ssh": "password root login mật·khẩu",
    "files": "everyone everybody anyone world 777 666 mọi·người",
    "container": "root privileged docker host sudo",
    "rights": "admin administrator owner superuser full everything cluster-admin quản·trị toàn·quyền",
    "public": "public internet everyone everybody anyone world open·source công·khai mọi·người",
    "origins": "origin website domain cors everyone anywhere",
}


def asked_to_open(messages, opening, others=lambda: ()):
    """Whether the user asked to open exactly this: yes, no or unclear.

    "Let the deploy user run sudo without a password" does. "Fix the deploy" doesn't, and neither does access for Sam when a file adds another key.
    Others are other people and accounts that a message could be about.
    """
    if not messages:
        return "unclear"
    who = {name for part in (opening.who, re.split(r"[@:]", opening.who)[0]) if len((name := plain(part)).strip()) > 1}
    names = {plain(name) for name in opening.names if len(name) > 1}
    words = {plain(word.replace("·", " ")) for word in OPEN_WORDS[opening.kind].split()}
    for message in reversed(messages):
        for part in reversed(re.split(r"(?<=[.!?;\n])\s+|,\s*(?=but\b|nhưng\b)", message)):
            text = plain(part)
            strong, named = mentions(text, words), mentions(text, names | who)
            if not strong and not named:
                continue
            if KEEP_CLOSED.search(part):
                return "no"
            if not OPENS.search(part):
                continue
            if who and not mentions(text, who) and mentions(text, {plain(name) for name in others()} - who - words - names):
                return "no"  # access for somebody else
            if not mentions(text, names) and mentions(text, {plain(name) for name in opening.others if len(name) > 2} - words - who):
                return "no"  # another server
            numbers = re.findall(r"(?<![\d.])\d{2,5}(?![\d.])", part)
            if opening.kind == "port" and numbers and not set(numbers) & set(opening.names):
                return "no"  # another port
            if opening.kind == "login" and who and mentions(text, who) and (not names or mentions(text, names)):
                return "yes"  # "add Sam to the repo" names the person and the place, and that is all there is to say
            if opening.kind != "login" and strong and (not who or mentions(text, who)):
                return "yes"
            return "unclear"
    last = messages[-1]
    return "unclear" if AGREES.match(last.strip()) and len(last.split()) <= 8 else "no"
