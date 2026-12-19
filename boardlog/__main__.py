import argparse
import json
import sys
from pathlib import Path

from .core import InputError, evaluate, load_plan
from .report import html_report, text_report


def main(argv=None):
    parser = argparse.ArgumentParser(description="Check a DC voltage log offline.")
    parser.add_argument("plan", type=Path)
    parser.add_argument("csv", type=Path)
    parser.add_argument("--json", action="store_true", help="send JSON to stdout")
    parser.add_argument("--html", type=Path, help="write a new standalone HTML file")
    args = parser.parse_args(argv)
    try:
        with args.plan.open(encoding="utf-8-sig") as plan:
            config = load_plan(plan)
        with args.csv.open(encoding="utf-8-sig", newline="") as records:
            report = evaluate(config, records)
        if args.html:
            page = html_report(report)
            with args.html.open("x", encoding="utf-8", newline="\n") as out:
                out.write(page)
        print(json.dumps(report, indent=2) if args.json else text_report(report))
    except (InputError, OSError, UnicodeError, ValueError) as exc:
        print(f"boardlog: {exc}", file=sys.stderr)
        return 2
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
