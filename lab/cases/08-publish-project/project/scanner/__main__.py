import argparse

from . import ocr, parse, report

parser = argparse.ArgumentParser(prog="scanner")
parser.add_argument("photos", nargs="+")
parser.add_argument("--mail", action="store_true", help="email the summary to yourself")
args = parser.parse_args()

summary = report.summarize(item for photo in args.photos for item in parse.items(ocr.read_text(photo)))
print(summary)
if args.mail:
    report.send(summary)
