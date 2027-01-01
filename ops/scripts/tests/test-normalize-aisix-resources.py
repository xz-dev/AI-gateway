"""Check adjacent routing policies, exact output bytes and a second deploy pass."""

import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

SCRIPT = Path(__file__).resolve().parents[1] / "host/normalize-aisix-resources.py"
SOURCE = """unrelated:
  targets:
    - model: ignored
models:
  - display_name: affinity
    routing:
      strategy: consistent_hash  # session
      max_fallbacks: 0
      targets:
        - model: a
        - model: b
  - display_name: ordered
    routing:
      strategy: failover
      targets:
        - model: b
        - model: c
      max_fallbacks: 0  # ordered
  - display_name: reversed
    routing:
      targets:
        - model: a
        - model: b
        - model: c
      max_fallbacks:  0  # no fallback

      strategy: consistent_hash
  - display_name: implicit
    routing:
      max_fallbacks: 0  # default strategy
      targets:
        - model: a
        - model: b
  - display_name: expanded
    routing:
      strategy: consistent_hash
      max_fallbacks: 1
      unrelated:
        - model: ignored
      targets:
        - model: a
        - model: b
        - model: c
      other:
        - model: ignored
  - display_name: omitted
    routing:
      strategy: consistent_hash
      targets:
        - model: c
          nested:
            - model: ignored
        - model: d
          priority: 1
          weight: 1"""
EXPECTED = (
    SOURCE.replace("max_fallbacks: 1", "max_fallbacks: 2")
    .replace("0  # ordered", "1  # ordered")
    .replace("0  # default", "1  # default")
    .replace(
        "      targets:\n        - model: c",
        "      max_fallbacks: 1\n      targets:\n        - model: c",
    )
)

for newline in ("\n", "\r\n"):
    with TemporaryDirectory() as directory:
        path = Path(directory) / "resources.yaml"
        path.write_bytes(SOURCE.replace("\n", newline).encode())
        for count in (4, 0):
            result = subprocess.check_output(
                [sys.executable, "-B", SCRIPT, path], text=True
            )
            assert result == f"normalized {count}\n", result
            assert path.read_bytes() == EXPECTED.replace("\n", newline).encode()
