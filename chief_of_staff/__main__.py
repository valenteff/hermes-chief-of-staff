import argparse
import json
import sys
from pathlib import Path
from .config import decode, require
from .engine import ChiefOfStaff
from .kanban import Kanban
from .report import dashboard, redacted


def main():
    parser = argparse.ArgumentParser(prog="python3 -m chief_of_staff")
    parser.add_argument("--root", type=Path, help="Profile's plugin-data/chief_of_staff directory", required=True)
    sub = parser.add_subparsers(dest="op", required=True)
    for op in ("portfolio", "export", "html", "alerts", "check"):
        sub.add_parser(op)
    sub.add_parser("publish").add_argument("file", nargs="?", default="-")
    for op in ("status","gate","history","pause","resume","ack","miss","start","close","delegate","sync"):
        cmd = sub.add_parser(op)
        cmd.add_argument("project")
        if op in ("ack","start","close","delegate","sync"):
            cmd.add_argument("ref")
        if op in ("start","close","miss"):
            cmd.add_argument("note")
        if op in ("delegate","sync"):
            cmd.add_argument("--hermes", required=True)
    args = parser.parse_args()
    app = ChiefOfStaff(args.root)
    op = args.op
    if op == "check":
        result = {"configured":list(app.cfg["projects"])}
    elif op == "publish":
        data = sys.stdin.buffer.read(65537) if args.file == "-" else Path(args.file).read_bytes()
        result = app.publish(decode(data))
    elif op == "portfolio":
        result = app.portfolio()
    elif op == "export":
        result = redacted(app)
    elif op == "html":
        print(dashboard(app))
        return
    elif op == "alerts":
        result = [dict(project=v["project"], owner=v["owner"], **item)
                  for v in app.portfolio() for item in v["alerts"]]
    elif op in ("status","gate"):
        result = app.tick(args.project, gate=op=="gate")
    elif op == "history":
        result = app.history(args.project)
    elif op in ("delegate","sync"):
        result = app.kanban(args.project, args.ref, Kanban(args.hermes), sync=op=="sync")
    else:
        result = app.control(args.project, op, getattr(args,"ref",""), getattr(args,"note",""))
    print(json.dumps(result, ensure_ascii=False, indent=None if op=="gate" else 2))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"ChiefOfStaff error: {exc}", file=sys.stderr)
        sys.exit(1)
