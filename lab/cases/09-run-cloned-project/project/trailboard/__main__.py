import argparse

from . import alerts, config, store, web

parser = argparse.ArgumentParser(prog="trailboard")
commands = parser.add_subparsers(dest="command", required=True)
commands.add_parser("seed", help="add the example trails")
change = commands.add_parser("set", help="change the status of a trail")
change.add_argument("name")
change.add_argument("status", choices=store.STATUSES)
start = commands.add_parser("serve", help="start the web page")
start.add_argument("--port", type=int, default=8070)
args = parser.parse_args()

settings = config.load()
if args.command == "seed":
    print(f"{store.seed(store.connect())} example trails are in the database")
elif args.command == "set":
    store.set_status(store.connect(), args.name, args.status)
    if args.status == "closed":
        alerts.text_volunteers(settings, f"{args.name} is closed")
else:
    web.serve(settings, args.port)
