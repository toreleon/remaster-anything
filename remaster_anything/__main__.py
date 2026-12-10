import argparse
import json
from pathlib import Path
import sys

from .pipeline import build, verify


def main(argv=None):
    parser = argparse.ArgumentParser(prog="remaster", description="Work with offline Audition floor and lobby assets.")
    commands = parser.add_subparsers(dest="command", required=True)
    make = commands.add_parser("build", help="Author a PBR disk and render the recipe's review frames.")
    make.add_argument("recipe", type=Path)
    make.add_argument("--out", required=True, type=Path)
    make.add_argument("--cache", default=Path(".cache/references"), type=Path)
    make.add_argument("--offline", action="store_true", help="Use only verified local references.")
    check = commands.add_parser("verify", help="Recheck hashes and every masked reference frame.")
    check.add_argument("directory", type=Path)
    lobby = commands.add_parser("export-lobby", help="Export the extracted native VTC 6.26 lobby as a static GLB.")
    lobby.add_argument("native", type=Path, help="Directory containing the extracted model/ tree.")
    lobby.add_argument("--scene", choices=["main-lobby", "dancinghall"], default="main-lobby")
    lobby.add_argument("--out", required=True, type=Path, help="Destination .glb file.")
    args = parser.parse_args(argv)
    try:
        if args.command == "export-lobby":
            from .vtc_lobby import export_lobby
            result = export_lobby(args.native, args.scene, args.out)
        else:
            if args.command == "build":
                report = build(args.recipe, args.out, args.cache, args.offline)
            else:
                report = verify(args.directory)
            result = {key: report[key] for key in ("title", "material", "mode", "shots")}
    except (OSError, ValueError, KeyError) as error:
        print(f"remaster: {error}", file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
