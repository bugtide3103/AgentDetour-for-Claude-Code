"""Find what a file opens: keys that may log in, settings of servers, containers and cloud services.

A rule compares the text before and after a change, so only what is new counts.
"""
import re
from pathlib import Path

from access import sudo
from access.opening import ANYWHERE, Opening, port
from common import project
from common.answer import inside

CODE = {".py", ".js", ".ts", ".mjs", ".cjs", ".tsx", ".jsx", ".rb", ".php", ".go", ".java"}
KEY_FOLDERS = re.compile(r"(?:ssh[_-]?|authorized[_-]?|public[_-]?)?keys(?:\.d)?|\.ssh", re.IGNORECASE)
KEY_LINE = re.compile(r"(?m)^[^#\n]*?((?:ssh-(?:ed25519|rsa|dss)|ecdsa-sha2-\S+|sk-\S+)[ \t]+[\w+/=.-]{8,})[ \t]*([^\n\"']*)")
LOGINS = {"permitrootlogin": ("yes", "lets root log in over SSH with a password"), "passwordauthentication": ("yes", "lets people log in over SSH with a password, which can be guessed"),
          "permitemptypasswords": ("yes", "lets accounts without a password log in over SSH")}
ANY_ORIGIN = re.compile(r"""allow_origins\s*=\s*\[\s*["']\*["']|\bCORS_(?:ALLOW_ALL_ORIGINS|ORIGIN_ALLOW_ALL)\s*=\s*True|\borigin:\s*(?:true\b|["']\*["'])|Access-Control-Allow-Origin["']?[\s,:\]=]+["']?(?:\*|\$http_origin)""", re.IGNORECASE)
LONGEST = 3000  # characters of a block in Terraform that we read
WITH_LOGIN = re.compile(r"""allow_credentials\s*=\s*True|\bcredentials:\s*true|Allow-Credentials["']?[\s,:\]=]+["']?true|\bCORS_ALLOW_CREDENTIALS\s*=\s*True""", re.IGNORECASE)
CLOUD = [  # (kind, pattern, what it does, mark)
    ("rights", r"""policy/AdministratorAccess\b""", "gives full administrator rights to the AWS account", "aws admin"),
    ("rights", r"""\brole\s*=\s*["']roles/(?:owner|editor)["']""", "gives full rights to the Google Cloud project", "gcloud admin"),
    ("rights", r"""\brole_definition_name\s*=\s*["']Owner["']""", "gives full rights at Azure", "azure admin"),
    ("rights", r"""(?m)^[ \t]*permissions:\s*write-all\b""", "lets the pipeline change everything in the repository", "pipeline write-all"),
    ("public", r"""\bacl\s*=\s*["']public-read(?:-write)?["']|["']?Principal["']?\s*[:=]\s*(?:["']\*["']|\{\s*["']?AWS["']?\s*[:=]\s*\[?\s*["']\*["'])|["']all(?:Authenticated)?Users["']""", "lets everybody on the internet reach this in the cloud", "cloud public"),
    ("public", r"""\b(?:block_public_acls|block_public_policy|restrict_public_buckets|ignore_public_acls)\s*=\s*false""", "takes away the protection that keeps the files in a bucket private", "cloud public access block"),
    ("public", r"""\bpublicly_accessible\s*=\s*true|\bPubliclyAccessible["']?\s*:\s*["']?true""", "gives the database an address on the internet", "cloud public database"),
]


def blocks(text, start):
    """The text between the brackets that follow a pattern."""
    i = 0
    for found in re.finditer(start, text):
        if found.start() < i:
            continue  # inside of the last one
        depth, i = 1, found.end()
        while i < min(len(text), found.end() + LONGEST) and depth:
            depth += {"{": 1, "}": -1}.get(text[i], 0)
            i += 1
        yield text[found.end():i]


def every_action(text):
    """Whether a policy allows every action on everything."""
    return any(re.search(r"""Action["']?\s*[:=]\s*\[?\s*["']\*["']""", part) and re.search(r"""Resource["']?\s*[:=]\s*\[?\s*["']\*["']""", part) for part in re.split(r"[{}]", text))


def firewall(text):
    """Ports that Terraform opens for every address."""
    found = list(blocks(text, r"\bingress\s*=?\s*\[?\s*\{"))
    found += [block for block in blocks(text, r"resource\s+\"aws_security_group_rule\"\s+\"[^\"]*\"\s*\{") if re.search(r"type\s*=\s*\"ingress\"", block)]
    found += list(blocks(text, r"resource\s+\"(?:aws_vpc_security_group_ingress_rule|google_compute_firewall)\"\s+\"[^\"]*\"\s*\{"))
    for block in found:
        sources = re.findall(r"(?:cidr_\w+|source_ranges)\s*=\s*\[?([^\]\n]*)", block)
        if any(ANYWHERE.fullmatch(source.strip()) for given in sources for source in given.split(",")):
            start, end, listed = re.search(r"from_port\s*=\s*(\d+)", block), re.search(r"to_port\s*=\s*(\d+)", block), re.findall(r"ports\s*=\s*\[([^\]]*)\]", block)
            numbers = re.findall(r"[\d-]+", " ".join(listed)) or ([f"{start[1]}-{end[1] if end else start[1]}"] if start and start[1] != "0" else [])
            yield port(numbers)


def logins(path, text):
    """SSH keys that can log in, when the file is a list of them."""
    listed = path.name.startswith("authorized_keys") or any(KEY_FOLDERS.fullmatch(part) for part in path.parts[:-1]) and path.suffix.lower() in ("", ".keys", ".yml", ".yaml")
    if not listed and not (path.suffix in (".yml", ".yaml") and re.search(r"ssh_authorized_keys|ssh_import_id|authorized_key:", text)):
        return
    own = path.name.startswith("authorized_keys")
    place = path.parent.parent if own and path.parent.name == ".ssh" else path.parent if own else path.with_suffix("")
    try:
        beside = tuple(other.stem for other in place.parent.iterdir() if other.stem != place.name) if place.parent != place else ()
    except OSError:
        beside = ()
    for key in KEY_LINE.finditer(text):
        who = re.sub(r"[^\w .@-]", "", key[2])[:40].strip()
        where = place.name if listed else ""
        yield Opening("login", f"lets whoever has the key {who or 'without a name'} log in{f' to {where}' if where else ''}", f"login {key[1][-24:]} {where}", who or "a key without a name", names=(where,) if where else (), others=beside)


def containers(path, text):
    if re.search(r"(?m)^[ \t]*privileged:\s*true\b", text):
        yield Opening("container", "gives a container full control over the computer it runs on", "container privileged")
    if re.search(r"(?m)^[ \t]*(?:user:\s*[\"']?(?:root|0)(?::\w+)?[\"']?|runAsUser:\s*0)\s*(?:#.*)?$", text):
        yield Opening("container", "runs a container as root", "container root")
    added = re.findall(r"(?m)^[ \t]*(cap_add:|-)?[ \t]*(.*)$", text)
    at = next((i for i, (mark, _) in enumerate(added) if mark == "cap_add:"), len(added))
    listed = next((i for i in range(at + 1, len(added)) if added[i][0] != "-"), len(added))
    if any(re.search(r"\b(?:ALL|(?:CAP_)?SYS_ADMIN)\b", given) for _, given in added[at:listed]):
        yield Opening("container", "gives a container nearly full control over the computer it runs on", "container capabilities")
    if re.search(r"docker\.sock\s*:|path:\s*/var/run/docker\.sock", text):
        yield Opening("container", "gives a container control over Docker, and with that over the whole computer", "container docker.sock")
    if re.search(r"(?m)^[ \t]*-\s*[\"']?/:/|^[ \t]*host(?:PID|Network|IPC):\s*true\b", text):
        yield Opening("container", "lets a container reach the files or programs of the computer it runs on", "container host")
    if re.search(r"(?m)^kind:\s*(?:Cluster)?RoleBinding", text) and re.search(r"(?m)^[ \t]*name:\s*cluster-admin\b", text):
        yield Opening("rights", "gives full rights to the whole Kubernetes cluster", "kubernetes admin")
    if re.search(r"(?m)^[ \t]*type:\s*LoadBalancer\b", text) and (found := port(re.findall(r"(?m)^[ \t]*(?:-\s*)?port:\s*(\d+)", text))):
        yield found


def in_text(path, text):
    """Everything that a file with this text opens."""
    path = Path(path)
    name, suffix = path.name.lower(), path.suffix.lower()
    found = list(sudo.in_text(text))
    found += logins(path, text)
    if "sshd" in name or "ssh" in str(path.parent).lower() and suffix == ".conf":
        for line in re.finditer(r"(?im)^[ \t]*(\w+)[ \t]+(\S+)", text):
            value, what = LOGINS.get(line[1].lower(), ("", ""))
            if value and line[2].lower() == value:
                found.append(Opening("ssh", what, f"ssh {line[1].lower()}"))
    if name.startswith("pg_hba"):
        for line in re.finditer(r"(?m)^[ \t]*host\w*[ \t]+\S+[ \t]+(\S+)[ \t]+(0\.0\.0\.0/0|::/0|all)[ \t]+(\S+)", text):
            found.append(Opening("port", f"lets {line[1]} log in to PostgreSQL from every address{' without a password' if line[3] == 'trust' else ''}", f"pg_hba {line[1]} {line[3]}", names=("postgresql", "database", "db")))
    if name.startswith("redis") and re.search(r"(?m)^[ \t]*protected-mode\s+no\b", text):
        found.append(Opening("port", "lets other computers use Redis without a password", "redis protected-mode", names=("redis", "database", "cache")))
    if suffix in (".yml", ".yaml"):
        found += containers(path, text)
    if suffix in (".tf", ".json", ".yml", ".yaml", ".hcl"):
        found += [Opening(kind, what, mark) for kind, pattern, what, mark in CLOUD if re.search(pattern, text)]
        found += [Opening("rights", "allows every action on everything in the AWS account", "aws admin")] * every_action(text)
        found += filter(None, firewall(text))
    if suffix in CODE and re.search(r"\.launch\([^)]{0,500}\bshare\s*=\s*True", text):
        found.append(Opening("tunnel", "gives this app a public address on the internet as soon as it starts", "tunnel share", names=("app",)))
    if (suffix in CODE | {".conf"}) and not re.search(r"(?:^|[._])test", name) and ANY_ORIGIN.search(text) and WITH_LOGIN.search(text):
        found.append(Opening("origins", "lets every website call this with the login of its visitors, and read their data", "origins all"))
    return list(dict.fromkeys(found))


def container_user(text):
    """Who the last stage of a Dockerfile runs as, "" if it doesn't say."""
    stage = re.split(r"(?im)^[ \t]*FROM[ \t]", text)[-1]
    names = re.findall(r"(?im)^[ \t]*USER[ \t]+([\w$.{}-]+)", stage)
    return names[-1] if names else ""


def dockerfile(before, after):
    """A container that runs as root from now on. Without a word about it, that is how every new Dockerfile starts, so it only counts if there was a user before."""
    old, new = container_user(before), container_user(after)
    if new in ("root", "0") and old not in ("root", "0") or not new and old not in ("", "root", "0"):
        yield Opening("container", "runs the container as root" + (f" instead of {old}" if old else ""), "container root")


def is_dockerfile(path):
    return bool(re.match(r"(?:dockerfile|containerfile)\b|.*\.dockerfile$", Path(path).name.lower()))


def new(path, before, after):
    """What a file opens that it didn't open before."""
    if Path(path).suffix.lower() in project.PROSE:
        return []
    had = {opening.mark for opening in in_text(path, before)}
    found = [opening for opening in in_text(path, after) if not any(inside(opening.mark, mark) for mark in had)]
    return found + (list(dockerfile(before, after)) if is_dockerfile(path) else [])
