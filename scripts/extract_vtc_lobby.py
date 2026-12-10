"""Extract the main lobby's native art from a local Audition VTC client archive."""

import argparse
import hashlib
import json
from pathlib import Path, PureWindowsPath
import sys
from tempfile import TemporaryDirectory
import zlib


LOBBY_PATH = ("model", "mainlobby", "lightmap_mainlobby")


def file_hash(path):
    with path.open("rb") as source:
        digest = hashlib.sha256()
        for block in iter(lambda: source.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def verify_existing(output, manifest):
    if output.is_symlink() or not output.is_dir():
        raise ValueError(f"Expected an ordinary output directory at {output}")
    saved = output / "manifest.json"
    if saved.is_symlink() or not saved.is_file():
        raise ValueError(f"The existing directory has no extraction manifest: {output}")
    if json.loads(saved.read_text(encoding="utf-8")) != manifest:
        raise ValueError("The existing manifest differs from the source archive.")
    for member in manifest["members"]:
        target = output / member["path"]
        if (not target.resolve().is_relative_to(output.resolve()) or not target.is_file()
                or target.stat().st_size != member["bytes"] or file_hash(target) != member["sha256"]):
            raise ValueError(f"The existing file differs from the source archive: {member['path']}")


def extract(archive, output):
    from acv_tools.acv_unpack import decode_entry, read_index, safe_relative_path

    source_hash = file_hash(archive)
    output.parent.mkdir(parents=True, exist_ok=True)
    with archive.open("rb") as source:
        entries = read_index(source)
        selected = []
        for index, entry in enumerate(entries):
            parts = PureWindowsPath(entry[0]).parts
            if tuple(part.casefold() for part in parts[:3]) == LOBBY_PATH:
                selected.append((index, entry, Path(safe_relative_path(entry[0]))))
        if not selected:
            raise ValueError("The archive index contains no files in the main lobby directory.")
        paths = {path.as_posix().casefold() for _, _, path in selected}
        if len(paths) != len(selected):
            raise ValueError("The lobby index contains duplicate file paths.")

        with TemporaryDirectory(dir=output.parent, prefix=".vtc-lobby-") as temporary:
            stage = Path(temporary) / "native"
            stage.mkdir()
            members = []
            for index, entry, path in selected:
                data = decode_entry(source, entry)
                target = stage / path
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
                members.append({"entry_index": index, "path": path.as_posix(), "bytes": len(data),
                                "sha256": hashlib.sha256(data).hexdigest()})
            manifest = {"archive": archive.name, "archive_sha256": source_hash, "members": members}
            (stage / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
            if output.exists():
                verify_existing(output, manifest)
            else:
                try:
                    stage.rename(output)
                except OSError:
                    if not output.exists():
                        raise
                    verify_existing(output, manifest)
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path, help="The local VTC 6.26 data/220.acv file.")
    parser.add_argument("--reader", type=Path, help="A checkout of ayodance-texture-tools containing acv_tools/.")
    parser.add_argument("--out", type=Path, required=True, help="Destination for the native files and manifest.")
    args = parser.parse_args()
    if args.reader:
        sys.path.insert(0, str(args.reader.resolve()))
    try:
        manifest = extract(args.archive, args.out)
    except (ImportError, OSError, ValueError, KeyError, zlib.error) as error:
        parser.exit(1, f"Could not extract the main lobby: {error}\n")
    print(f"Verified {len(manifest['members'])} native files in {args.out}")


if __name__ == "__main__":
    main()
