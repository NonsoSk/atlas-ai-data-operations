"""Check local links, headings, fenced examples and GFM pipe tables in Atlas documentation."""
import argparse
import os
import re
import unicodedata
from collections import Counter
from functools import lru_cache
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit

FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
HEADING = re.compile(r"^ {0,3}(#{1,6})\s+(.+?)\s*#*\s*$")
# Atlas uses inline Markdown links and images. Angle destinations can contain spaces.
LINK = re.compile(r"!?\[(?:\\.|[^\]\\])*\]\(\s*(?:<([^>]+)>|([^\s)]+))(?:\s+[\"'][^\"']*[\"'])?\s*\)")
CODE = re.compile(r"(`+)(.+?)\1")
LINE_RANGE = re.compile(r"L(\d+)(?:-L?(\d+))?$")
SEPARATOR = re.compile(r":?-+:?")


def table_cells(line):
    return [c.strip() for c in re.split(r"(?<!\\)\|", line.strip().strip("|"))]


@lru_cache(maxsize=None)
def read_page(path):
    lines = path.read_text(encoding="utf-8").splitlines()
    visible = []
    headings = set()
    errors = []
    counts = Counter()
    fence = None
    for number, line in enumerate(lines, 1):
        token = FENCE.match(line)
        if fence:
            if token and token[1][0] == fence[0][0] and len(token[1]) >= len(fence[0]) and not token[2].strip():
                fence = None
            visible.append("")
            continue
        if token:
            fence = (token[1], number)
            counts["fenced blocks"] += 1
            visible.append("")
            continue
        visible.append(line)
        header = HEADING.match(line)
        if header:
            counts["headings"] += 1
            name = CODE.sub(lambda m: m[2], header[2]).lower().strip()
            slug = "".join(c for c in name if c in "-_ " or unicodedata.category(c)[0] in "LMN").replace(" ", "-")
            anchor = slug
            index = 0
            while anchor in headings:
                index += 1
                anchor = f"{slug}-{index}"
            headings.add(anchor)
    if fence:
        errors.append((fence[1], "unclosed code fence"))
    if not counts["headings"]:
        errors.append((1, "document has no ATX heading"))

    # The repository uses explicit leading pipes on all Markdown tables.
    width = 0
    for index, line in enumerate(visible):
        if not line.lstrip().startswith("|"):
            width = 0
            continue
        cells = table_cells(line)
        if not width:
            width = len(cells)
            counts["tables"] += 1
            separator = table_cells(visible[index + 1]) if index + 1 < len(visible) else []
            if len(separator) != width or not all(SEPARATOR.fullmatch(cell) for cell in separator):
                errors.append((index + 1, "table header needs a matching delimiter row"))
        elif len(cells) != width:
            errors.append((index + 1, f"table expects {width} cells, found {len(cells)}"))
    return visible, headings, counts, errors


@lru_cache(maxsize=None)
def names_in(directory):
    return {entry.name for entry in directory.iterdir()} if directory.is_dir() else set()


def verify(root, manifest=None):
    root = root.resolve()
    members = None
    if manifest is None:
        pages = set(root.glob("*.md"))
        for tree in ("docs", "reports", "evidence"):
            pages.update((root / tree).rglob("*.md"))
    else:
        pages = {root / entry for entry in manifest if entry.endswith(".md")}
        members = {Path(entry) for entry in manifest}
        members.update(parent for entry in manifest for parent in Path(entry).parents)
    errors = []
    totals = Counter({"documents": len(pages)})
    for page in sorted(pages):
        if not page.is_file():
            errors.append((page, 1, "document missing from checkout"))
            continue
        visible, _, counts, findings = read_page(page)
        totals.update(counts)
        errors.extend((page, n, message) for n, message in findings)
        for number, line in enumerate(visible, 1):
            for link in LINK.finditer(CODE.sub("", line)):
                dest = link[1] or link[2]
                url = urlsplit(dest)
                if url.scheme or url.netloc:
                    totals["external links skipped"] += 1
                    continue
                totals["local links and images"] += 1
                raw_path = unquote(url.path)
                target = Path(os.path.normpath(page.parent / raw_path)) if raw_path else page
                message = None
                if target.is_relative_to(root) and target.resolve().is_relative_to(root):
                    rel = target.relative_to(root)
                    parent = root
                    for part in rel.parts:
                        if part not in names_in(parent):
                            message = "missing target or filename case mismatch"
                            break
                        parent /= part
                    if not message and members is not None and rel not in members:
                        message = "target missing from proposed tree"
                else:
                    message = "link leaves repository"
                anchor = unquote(url.fragment)
                if anchor and not message:
                    span = LINE_RANGE.fullmatch(anchor)
                    if span:
                        totals["source-line anchors"] += 1
                        last = int(span[2] or span[1])
                        if target.suffix == ".md" and parse_qs(url.query).get("plain") != ["1"]:
                            message = "Markdown source line needs ?plain=1 before the fragment"
                        elif not target.is_file() or not 1 <= int(span[1]) <= last <= len(target.read_bytes().splitlines()):
                            message = "source line out of bounds"
                    else:
                        totals["heading anchors"] += 1
                        if target.suffix != ".md" or anchor not in read_page(target)[1]:
                            message = "unknown heading anchor"
                if message:
                    errors.append((page, number, f"{message}: {dest}"))
    for path, number, message in errors:
        print(f"{path.relative_to(root)}:{number}: {message}")
    print(", ".join(f"{total} {kind}" for kind, total in totals.items()))
    print(f"{len(errors)} documentation errors")
    return bool(errors)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1], help="Path to the repository or a clean export")
    parser.add_argument("--manifest", type=Path, help="Optional newline-separated list of repository-relative public files")
    args = parser.parse_args()
    entries = set(args.manifest.read_text().splitlines()) if args.manifest else None
    raise SystemExit(verify(args.root, entries))
