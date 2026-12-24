"""Preserve the latest owner deck in a fresh run and inventory changes from the delivery."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import shutil
from tempfile import mkdtemp
from zipfile import ZipFile


def package_parts(file):
    with ZipFile(file) as deck:
        return {
            part.filename: sha256(deck.read(part)).hexdigest()
            for part in deck.infolist() if not part.is_dir()
        }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("latest", type=Path)
    parser.add_argument("delivered", type=Path)
    parser.add_argument("parent", type=Path)
    args = parser.parse_args()
    delivered = package_parts(args.delivered)
    args.parent.mkdir(parents=True, exist_ok=True)
    run = Path(mkdtemp(prefix="run.", dir=args.parent.resolve()))
    working = run / args.latest.name
    shutil.copyfile(args.latest, working)
    latest = package_parts(working)
    for source in (args.latest, args.delivered):
        record = source.with_name(source.name + ".roles.json")
        target = run / record.name
        if record.is_file() and not target.exists():
            shutil.copyfile(record, target)
    changes = {
        "added": sorted(latest.keys() - delivered.keys()),
        "removed": sorted(delivered.keys() - latest.keys()),
        "changed": sorted(key for key in latest.keys() & delivered.keys() if latest[key] != delivered[key]),
    }
    (run / "revision.json").write_text(json.dumps(changes, indent=2) + "\n", encoding="utf-8")
    print(f"Working copy: {working}")
    print(f"Package changes: {run / 'revision.json'}")


if __name__ == "__main__":
    main()
