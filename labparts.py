"""Search an offline collection of Markdown equipment cards."""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import re
import sys
import unicodedata

ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}")
MAX_BYTES = 1024 * 1024


def fold(s):
    return unicodedata.normalize("NFKC", s).casefold()


def linked(path):
    # Reparse points include directory junctions on Windows.
    return path.is_symlink() or bool(getattr(path.lstat(), "st_file_attributes", 0) & 1024)


def parse_card(file, root):
    if file.stat().st_size > MAX_BYTES:
        raise ValueError(f"card over 1 MiB: {file.name}")
    lines = file.read_text(encoding="utf-8-sig").splitlines()
    title = next((s[2:].strip() for s in lines if s.startswith("# ")), "")
    fields = {}
    headings = []
    for line in lines:
        if line.startswith("## "):
            headings.append(line[3:].strip())
        key, sep, value = line.replace("：", ":", 1).partition(":")
        key = key.strip().casefold()
        if sep and key in ("id", "tags", "model", "category"):
            if key in fields:
                raise ValueError(f"duplicate {key} in {file.name}")
            fields[key] = value.strip()
    if not title or not ID.fullmatch(fields.get("id", "")):
        raise ValueError(f"missing title or invalid ID in {file.name}")
    return {"id": fields["id"], "name": title, "model": fields.get("model", ""),
            "category": fields.get("category", ""),
            "tags": [s.strip() for s in re.split("[,，]", fields.get("tags", "")) if s.strip()],
            "headings": headings, "path": file.relative_to(root).as_posix()}


def fail(error):
    raise error


def catalog(root):
    root = Path(root)
    if not root.is_dir() or linked(root):
        raise ValueError("choose an ordinary directory")
    items = []
    for folder, dirs, files in os.walk(root, onerror=fail):
        base = Path(folder)
        dirs[:] = sorted(d for d in dirs if not d.startswith(".") and not linked(base / d))
        for name in sorted(files):
            path = base / name
            if name.startswith(".") or not name.casefold().endswith(".part.md"):
                continue
            if not linked(path) and path.is_file():
                items.append(parse_card(path, root))
    counts = Counter(fold(x["id"]) for x in items)
    duplicates = sorted(k for k, n in counts.items() if n > 1)
    if duplicates:
        raise ValueError("duplicate IDs: " + ", ".join(duplicates))
    return sorted(items, key=lambda x: fold(x["id"]))


def search(items, terms, any_term=False):
    match = any if any_term else all
    for card in items:
        fields = {k: fold(" ".join(v) if isinstance(v, list) else v)
                  for k, v in card.items()}
        hits = {t: [k for k, v in fields.items() if fold(t) in v] for t in terms}
        if not terms or match(hits.values()):
            yield dict(card, matches=hits)


def markdown(items):
    def safe(value):
        return re.sub(r"([\\|*_\[\]<>])", r"\\\1", value)
    rows = ["# Parts", "", "| ID | Name | Model | Tags | Card |",
            "| --- | --- | --- | --- | --- |"]
    for x in items:
        fields = (x["id"], x["name"], x["model"], ", ".join(x["tags"]), x["path"])
        rows.append("| " + " | ".join(map(safe, fields)) + " |")
    return "\n".join(rows)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("root", type=Path, help="folder containing *.part.md cards")
    ap.add_argument("terms", nargs="*", help="all terms must match unless --any is used")
    ap.add_argument("--any", action="store_true", help="match at least one search term")
    ap.add_argument("--format", choices=["text", "json", "md"], default="text")
    ap.add_argument("--out", type=Path, help="create a new file")
    args = ap.parse_intermixed_args(argv)
    try:
        matches = list(search(catalog(args.root), args.terms, args.any))
        if args.format == "json":
            text = json.dumps(matches, ensure_ascii=False, indent=2)
        elif args.format == "md":
            text = markdown(matches)
        else:
            text = "\n".join(
                f"{x['id']}\t{x['name']}\t{x['path']}" for x in matches) or "No matching cards."
        if args.out:
            if args.out.name.casefold().endswith(".part.md"):
                raise ValueError("the output must not be a card")
            with args.out.open("x", encoding="utf-8") as output:
                output.write(text + "\n")
        else:
            print(text)
    except (OSError, ValueError) as error:
        print(f"catalog error: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
