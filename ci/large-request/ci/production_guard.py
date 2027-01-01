"""Reject capacity harness markers in tracked deployment inputs, without printing values."""
import subprocess
import sys
from pathlib import Path

# git grep searches tracked working files only, not private inventories or runtime config.
INPUTS = ("compose*.yaml", "compose*.yml", ".env.example", "ops/ansible/",
          "services/*.example.*", "private-config/", "private-config.example/")
MARKERS = (r"compliance/accept|Compliance Commitment|"
           r"CAPACITY_MEMINFO|MEMINFO_MODE|MEMINFO_LOW_KB|AVAIL_TARGET_MIB|CPA_MEM\b|CPA_GOMEMLIMIT")


def violations(repo):
    result = subprocess.run(
        ["git", "grep", "-ilzE", MARKERS, "--", *INPUTS], cwd=repo, check=False, capture_output=True,
    )
    if result.returncode not in (0, 1) or result.stderr:
        raise RuntimeError("could not check tracked production inputs")
    return result.stdout.decode().split("\0")[:-1]


if __name__ == "__main__":
    paths = violations(Path(__file__).resolve().parents[3])
    for path in paths:
        print(f"{path}: CI-only compliance or memory marker", file=sys.stderr)
    sys.exit(bool(paths))
