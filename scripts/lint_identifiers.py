"""Check public skill source for private paths and identifiers from a local list."""
import argparse
from pathlib import Path
import re


def scan(root, list_file):
    identifiers = [
        (n, line.strip()) for n, line in enumerate(list_file.read_text(encoding="utf-8").splitlines(), 1)
        if line.strip() and not line.lstrip().startswith("#")
    ]
    patterns = [(n, re.compile(r"(?<![\w])" + re.escape(value) + r"(?![\w])", re.I)) for n, value in identifiers]
    private_path = re.compile(r"/(?:Users|Volumes)/[\w.~+-]", re.I)
    files = [root / "README.md", root / "SKILL.md"]
    for folder in ("stages", "references", "lib", "scripts", "templates", "examples"):
        files.extend(p for p in (root / folder).rglob("*")
                     if p.suffix.lower() in {".md", ".js", ".py", ".sh", ".r", ".json"}
                     and not {"out", "img", "render", "node_modules"}.intersection(p.relative_to(root).parts))
    hits = []
    for file in sorted(p for p in files if p.is_file() and p.resolve() != list_file.resolve()):
        for row, text in enumerate(file.read_text(encoding="utf-8").splitlines(), 1):
            if private_path.search(text):
                hits.append((file.relative_to(root), row, None))
            hits.extend((file.relative_to(root), row, n) for n, pattern in patterns if pattern.search(text))
    return hits


def main():
    root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("list", type=Path, nargs="?", default=root / "private-project-identifiers.txt")
    parser.add_argument("--root", type=Path, default=root)
    args = parser.parse_args()
    if not args.list.is_file():
        parser.error("Supply a local identifier list, one literal identifier per line")
    hits = scan(args.root, args.list)
    for file, row, entry in hits:
        finding = "private absolute path" if entry is None else f"matches identifier on list line {entry}"
        print(f"{file}:{row}: {finding}")
    print(f"{len(hits)} private path or identifier matches")
    return bool(hits)


if __name__ == "__main__":
    raise SystemExit(main())
