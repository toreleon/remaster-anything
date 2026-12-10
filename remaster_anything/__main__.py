import argparse
import json
from pathlib import Path
import sys

from .pipeline import build, verify


def main(argv=None):
    parser = argparse.ArgumentParser(prog="remaster", description="Build and check an offline floor remix.")
    commands = parser.add_subparsers(dest="command", required=True)
    make = commands.add_parser("build", help="Author a PBR disk and render the recipe's review frames.")
    make.add_argument("recipe", type=Path)
    make.add_argument("--out", required=True, type=Path)
    make.add_argument("--cache", default=Path(".cache/references"), type=Path)
    make.add_argument("--offline", action="store_true", help="Use only verified local references.")
    check = commands.add_parser("verify", help="Recheck hashes and every masked reference frame.")
    check.add_argument("directory", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.command == "build":
            report = build(args.recipe, args.out, args.cache, args.offline)
        else:
            report = verify(args.directory)
    except (OSError, ValueError, KeyError) as error:
        print(f"remaster: {error}", file=sys.stderr)
        return 1
    print(json.dumps({k: report[k] for k in ("title", "material", "mode", "shots")}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
