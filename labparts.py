"""Search an offline collection of Markdown equipment cards."""
import argparse
import csv
import io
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


def scan(root):
    """Collect per-card diagnostics. Abort on directory traversal failures."""
    root = Path(root)
    if not root.is_dir() or linked(root):
        raise ValueError("choose an ordinary directory")
    items, errors, locations = [], [], {}
    for folder, dirs, files in os.walk(root, onerror=fail):
        base = Path(folder)
        dirs[:] = sorted(d for d in dirs if not d.startswith(".") and not linked(base / d))
        for name in sorted(files):
            path = base / name
            if name.startswith(".") or not name.casefold().endswith(".part.md"):
                continue
            try:
                if linked(path) or not path.is_file():
                    continue
                item = parse_card(path, root)
            except (OSError, ValueError) as exc:
                if isinstance(exc, OSError):
                    message = "cannot read card"
                elif isinstance(exc, UnicodeDecodeError):
                    message = "invalid UTF-8"
                else:
                    message = str(exc)
                errors.append({"paths": [path.relative_to(root).as_posix()], "error": message})
                continue
            items.append(item)
            locations.setdefault(fold(item["id"]), []).append(item["path"])
    for key, paths in sorted(locations.items()):
        if len(paths) > 1:
            errors.append({"paths": paths, "error": f"duplicate IDs: {key}"})
    return sorted(items, key=lambda x: fold(x["id"])), errors


def diagnostic(error):
    return error["error"] + " (" + ", ".join(error["paths"]) + ")"


def catalog(root):
    items, errors = scan(root)
    if errors:
        raise ValueError(diagnostic(errors[0]))
    return items


def search(items, terms, any_term=False, *, tags=(), category=None):
    match = any if any_term else all
    required = {fold(tag.strip()) for tag in tags}
    wanted = fold(category.strip()) if category is not None else None
    terms = [(term, fold(term)) for term in terms]
    for card in items:
        if wanted is not None and fold(card["category"]) != wanted:
            continue
        if required and not required.issubset(map(fold, card["tags"])):
            continue
        fields = {k: fold(" ".join(v) if isinstance(v, list) else v)
                  for k, v in card.items()}
        hits = {t: [k for k, v in fields.items() if needle in v] for t, needle in terms}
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


def csv_catalog(items):
    """Export only display fields. Prefix potential spreadsheet formulas."""
    def cell(value):
        value = re.sub(r"[\x00-\x1f]", " ", value)
        if fold(value).lstrip(" \t\ufeff").startswith(("=", "+", "-", "@")):
            return "'" + value
        return value

    output = io.StringIO(newline="")
    writer = csv.writer(output, lineterminator="\n", quoting=csv.QUOTE_ALL)
    writer.writerow(["id", "name", "model", "category", "tags"])
    for x in items:
        values = (x["id"], x["name"], x["model"], x["category"], ", ".join(x["tags"]))
        writer.writerow(map(cell, values))
    return output.getvalue().removesuffix("\n")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--version", action="version", version="LabParts 0.1.0")
    ap.add_argument("root", type=Path, help="folder containing *.part.md cards")
    ap.add_argument("terms", nargs="*", help="all terms must match unless --any is used")
    ap.add_argument("--any", action="store_true", help="match at least one search term")
    ap.add_argument("--check", action="store_true", help="validate all cards and report problems")
    ap.add_argument("--tag", action="append", default=[], help="require an exact tag, repeat for AND")
    ap.add_argument("--category", help="require an exact category")
    ap.add_argument("--format", choices=["text", "json", "md", "csv"], default="text")
    ap.add_argument("--out", type=Path, help="create a new file")
    args = ap.parse_intermixed_args(argv)
    try:
        if args.check:
            if (args.terms or args.any or args.tag or args.category is not None
                    or args.out or args.format not in ("text", "json")):
                raise ValueError("--check accepts only a folder and --format text or json")
            items, errors = scan(args.root)
            if args.format == "json":
                print(json.dumps({"parsed": len(items), "errors": errors}, indent=2))
            else:
                print(f"Parsed {len(items)} cards, {len(errors)} problems")
                for error in errors:
                    print(diagnostic(error))
            return 2 if errors else 0
        if any(not tag.strip() for tag in args.tag):
            raise ValueError("empty tag")
        matches = list(search(catalog(args.root), args.terms, args.any,
                              tags=args.tag, category=args.category))
        if args.format == "json":
            text = json.dumps(matches, ensure_ascii=False, indent=2)
        elif args.format == "md":
            text = markdown(matches)
        elif args.format == "csv":
            text = csv_catalog(matches)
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
