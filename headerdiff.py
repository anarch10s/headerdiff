import argparse
import json
import re
import sys
from pathlib import Path

VERSION = "0.1.0"
LIMIT = 256 * 1024
STATUS = re.compile(r"HTTP/(?:1\.[01]|[23](?:\.0)?) ([1-5][0-9]{2})(?: [\x20-\x7e]*)?")
NAME = re.compile(r"[!#$%&'*+.^_`|~0-9A-Za-z-]+")
VISIBLE = {"cache-control", "content-type", "vary", "referrer-policy", "x-content-type-options"}


class BadHeaders(ValueError):
    pass


def read_headers(path):
    with Path(path).open("rb") as source:
        raw = source.read(LIMIT + 1)
    if len(raw) > LIMIT:
        raise BadHeaders("file exceeds 256 KiB")
    if not raw:
        raise BadHeaders("empty input")
    lines = raw.replace(b"\r\n", b"\n").split(b"\n")
    headers = {}
    status = None
    for index, raw_line in enumerate(lines, 1):
        if not raw_line:
            break
        line = raw_line.decode("latin-1")
        if any((ord(char) < 32 and char != "\t") or ord(char) == 127 for char in line):
            raise BadHeaders(f"line {index}: control character")
        if index == 1 and line.startswith("HTTP/"):
            status_line = STATUS.fullmatch(line)
            if not status_line:
                raise BadHeaders("line 1: invalid status line")
            status = int(status_line[1])
            continue
        name, sep, value = line.partition(":")
        if not sep or not NAME.fullmatch(name):
            raise BadHeaders(f"line {index}: invalid header")
        headers.setdefault(name.lower(), []).append(value.strip(" \t"))
    if status is None and not headers:
        raise BadHeaders("no header block")
    return status, headers


def compare(before, after, show_values=False):
    old_status, old_headers = before
    new_status, new_headers = after
    data = {"status": None, "headers": []}
    if old_status != new_status:
        data["status"] = {"before": old_status, "after": new_status}
    for name in sorted(old_headers.keys() | new_headers.keys()):
        old, new = old_headers.get(name, []), new_headers.get(name, [])
        if old == new:
            continue
        kind = "added" if not old else "removed" if not new else "changed"
        row = {"name": name, "change": kind, "before_count": len(old), "after_count": len(new)}
        if show_values and name in VISIBLE:
            row.update(before=old, after=new)
        data["headers"].append(row)
    return data


def main(argv=None):
    parser = argparse.ArgumentParser(prog="headerdiff", description="Diff two saved HTTP response header blocks.")
    parser.add_argument("--version", action="version", version=VERSION)
    parser.add_argument("before")
    parser.add_argument("after")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--values", action="store_true", help="show values only for selected configuration headers")
    args = parser.parse_args(argv)
    snapshots = []
    for label, path in (("baseline", args.before), ("candidate", args.after)):
        try:
            snapshots.append(read_headers(path))
        except OSError:
            print(f"headerdiff: cannot read {label}", file=sys.stderr)
            return 2
        except BadHeaders as error:
            print(f"headerdiff: {label}: {error}", file=sys.stderr)
            return 2
    changes = compare(*snapshots, show_values=args.values)
    different = bool(changes["status"] or changes["headers"])
    if args.json:
        print(json.dumps(changes, ensure_ascii=True))
    elif not different:
        print("no header changes")
    else:
        if status := changes["status"]:
            print(f"status: {status['before'] or '-'} -> {status['after'] or '-'}")
        for row in changes["headers"]:
            detail = f"{row['before_count']} -> {row['after_count']} values"
            if "before" in row:
                detail = f"{json.dumps(row['before'])} -> {json.dumps(row['after'])}"
            print(f"{row['change']:7} {row['name']}: {detail}")
    return int(different)


if __name__ == "__main__":
    raise SystemExit(main())
