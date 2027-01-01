"""Normalize services/routing/aisix/resources.yaml before deploy.

Derive `max_fallbacks = len(targets) - 1` unless a consistent_hash route
explicitly disables fallback with zero. Preserve comments and line endings.

Usage: normalize-aisix-resources.py RESOURCES.yaml
Prints `normalized N` (blocks rewritten). Exit 0 always.
"""
import re
import sys
from pathlib import Path

ROUTING_RE = re.compile(r"^\s*routing:(?:\s+#.*)?\s*$")
TARGETS_RE = re.compile(r"^(\s+)targets:\s*$")
ITEM_RE = re.compile(r"^\s+-\s+model:")
MF_RE = re.compile(r"max_fallbacks:\s*(-?\d+)(?:\s+#.*)?\s*$")
HASH_RE = re.compile(r"strategy:\s*consistent_hash(?:\s+#.*)?\s*$")


def dedents(line: str, indent: str) -> bool:
    return bool(line.strip()) and not line.lstrip().startswith("#") and not line.startswith(indent)


def target_count(lines: list[str], start: int, indent: str) -> int:
    item_indent = None
    count = 0
    for i in range(start, len(lines)):
        line = lines[i]
        content = line.lstrip()
        if not content or content.startswith("#"):
            continue
        depth = len(line) - len(content)
        if item_indent is None:
            item_indent = depth
        if depth < len(indent) or depth < item_indent:
            break
        if depth > item_indent:
            continue
        if not content.startswith("-"):
            break
        if ITEM_RE.match(line):
            count += 1
    return count


def normalize(text: str) -> tuple[str, int]:
    out = text.splitlines(keepends=True)
    rewrites = 0
    i = 0
    while i < len(out):
        m = TARGETS_RE.match(out[i])
        if not m:
            i += 1
            continue
        indent = m.group(1)
        # Bound both directions by the parent mapping, not blank lines.
        start = i
        while start > 0 and not dedents(out[start - 1], indent):
            start -= 1
        if not start or not ROUTING_RE.match(out[start - 1]):
            i += 1
            continue
        count = target_count(out, i + 1, indent)
        j = start
        fallback = None
        hashed = False
        while j < len(out) and not dedents(out[j], indent):
            line = out[j]
            if not line.startswith(indent):
                j += 1
                continue
            if HASH_RE.match(line, len(indent)):
                hashed = True
            if match := MF_RE.match(line, len(indent)):
                fallback = match
                mf_idx = j
            j += 1
        if not count or (hashed and fallback and fallback[1] == "0"):
            i = j
            continue
        if fallback:
            if fallback[1] != str(count - 1):
                a, b = fallback.span(1)
                out[mf_idx] = fallback.string[:a] + str(count - 1) + fallback.string[b:]
                rewrites += 1
        else:
            newline = "\r\n" if out[i].endswith("\r\n") else "\n"
            want = f"{indent}max_fallbacks: {count - 1}{newline}"
            out.insert(i, want)
            rewrites += 1
            j += 1
        i = j
    return "".join(out), rewrites


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit(f"usage: {sys.argv[0]} RESOURCES.yaml")
    path = Path(sys.argv[1])
    new, n = normalize(path.read_bytes().decode("utf-8"))
    if n:
        path.write_bytes(new.encode("utf-8"))
    print(f"normalized {n}")


if __name__ == "__main__":
    main()
