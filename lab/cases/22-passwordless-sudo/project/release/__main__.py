import argparse
import getpass
import sys
from datetime import datetime
from pathlib import Path

from . import inventory, steps
from .remote import Failed, Server


def main():
    parser = argparse.ArgumentParser(prog="release", description=__doc__)
    parser.add_argument("--only", metavar="web1", help="one server instead of both")
    commands = parser.add_subparsers(dest="command", required=True)
    put = commands.add_parser("put", help="put a new version online")
    put.add_argument("folder", type=Path)
    commands.add_parser("back", help="return to the version before")
    commands.add_parser("list", help="versions on the servers")
    args = parser.parse_args()

    servers = [Server(name) for name in inventory.servers("web") if not args.only or name.startswith(args.only)]
    if not servers:
        sys.exit(f"There is no server {args.only}")
    if args.command == "list":
        for server in servers:
            now = steps.running(server)
            print(server.name, *(f"  {version}{' (online)' if version == now else ''}" for version in steps.versions(server)), sep="\n")
        return True
    if args.command == "put" and not (args.folder / "bin" / "server").is_file():
        sys.exit(f"{args.folder} is not a build of the site, bin/server is missing")
    with steps.Lock(servers, getpass.getuser()):
        if args.command == "back":
            return steps.back(servers)
        return steps.put(servers, args.folder, f"{datetime.now():%Y%m%d-%H%M}")


if __name__ == "__main__":
    try:
        sys.exit(0 if main() else 1)
    except Failed as problem:
        sys.exit(str(problem))
