#!/usr/bin/env python3
"""manifest -> lock emitter (task 8.2): write compatibility-lock.json from a finished ladder run.

usage: lock_from_manifest.py RUN_DIR [OUT]      (OUT default RUN_DIR/compatibility-lock.json)
Reads manifest.json, summary.json, results.jsonl and restarts.json from RUN_DIR.
A red or partial run publishes no lock: exit 1 unless every required rung passed.
Exit 2 when a hop has no image digest, or runs a plain base image with a mounted binary (gate 7.5 style runs):
such a run names no component image, so it cannot enter a lock."""
import hashlib, json, os, sys, time
from verdict import DEFAULT_INPUT_BYTES, MIB, NIGHTLY_INPUT_BYTES, check

HOP_KEYS = {"keeper": "keeper", "bridge": "bridge", "sub2api": "sub2api", "aisix": "aisix", "cpa": "cpa",
            "pg": "postgres", "redis": "redis", "mock": "mock_base",
            "firewall": "firewall", "apisix-models": "apisix-models", "squid": "squid"}
COMPONENTS = ("keeper", "bridge", "sub2api", "aisix", "cpa", "firewall", "apisix-models", "squid")
BASE_IMAGES = ("docker.io/library/alpine", "docker.io/library/debian")
# design D4 / keeper gate.go footprint(): the factors keeper's gate uses today (basis "declared")
FOOTPRINT = {"basis": "declared",
             "k_disk": {"keeper": 2, "bridge": 1, "sub2api": 1, "aisix": 1, "cpa": 2},
             "k_mem": {"keeper": 0, "bridge": 0, "sub2api": 0.1, "aisix": 0.1, "cpa": 0.1},
             "k_skel": {"keeper": 0, "bridge": 0, "sub2api": 17, "aisix": 5, "cpa": 9},
             "s_ticket_bytes": 8 * MIB, "p_h_bytes": 16 * MIB}
# design D2: S = 16 MiB without a ticket, 8 MiB with one; L per fallback path is measured by CI (null until then)
INLINE = {h: {"untick": 16 * MIB, "ticketed": 8 * MIB} for h in ("sub2api", "aisix", "cpa")}
FALLBACK = {"/v1/chat/completions": None, "/responses/compact": None}


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def repo(ref):
    """image reference without tag or digest"""
    name = ref.split("@", 1)[0]
    last = name.rsplit("/", 1)
    return name.rsplit(":", 1)[0] if ":" in last[-1] else name


def recorded_zero(value):
    return type(value) is int and value == 0


def complete_sample(hop, sample):
    if not isinstance(sample, dict):
        return False
    peak, events = sample.get("peak_rung"), sample.get("events_delta")
    if type(peak) is not int or peak < 0 or not isinstance(events, dict) or not recorded_zero(events.get("oom_kill")):
        return False
    if hop in ("keeper", "aisix") and sample.get("stat_max") is not None:
        stat = sample["stat_max"]
        if not isinstance(stat, dict):
            return False
        criterion = stat.get("keeper_criterion")
        if criterion is not None and (type(criterion) is not int or criterion < 0):
            return False
    return True


def main():
    run = sys.argv[1]
    out = sys.argv[2] if len(sys.argv) > 2 else os.path.join(run, "compatibility-lock.json")
    summary = json.load(open(os.path.join(run, "summary.json")))
    if summary.get("verdict") != "pass":
        print(f"verdict {summary.get('verdict')!r}: red run, no lock written", file=sys.stderr)
        return 1
    nightly = summary.get("nightly")
    # Explicit ladder arguments select diagnostics, not the minimum coverage for a lock.
    required = NIGHTLY_INPUT_BYTES if nightly else DEFAULT_INPUT_BYTES
    rows = summary.get("rungs") or []
    names = [r["rung"] for r in rows if r.get("pass") is True]
    missing = set(required).difference(names)
    if missing or len(names) != len(rows):
        print(f"no lock: failed or missing ladder rungs {sorted(missing)}", file=sys.stderr)
        return 1
    man = json.load(open(os.path.join(run, "manifest.json")))
    flags = man.get("flags") or {}
    cap = (1024 if nightly else 256) * MIB
    if (type(nightly) is not bool or nightly != (flags.get("NIGHTLY") == "1")
            or flags.get("CAP_BYTES") != str(cap) or summary.get("cap_bytes") != cap):
        print("no lock: inconsistent ladder mode or cap", file=sys.stderr)
        return 1
    cons, images, errs = man.get("containers") or {}, {}, []
    for c, key in HOP_KEYS.items():
        if c in ("firewall", "apisix-models", "squid") and not nightly:
            continue
        x = cons.get(c)
        if not x:
            errs.append(f"{c}: not in the manifest"); continue
        dig = x.get("image_digest") or ""
        if not dig.startswith("sha256:") or len(dig) != 71:
            errs.append(f"{c}: no image digest ({x.get('image')})"); continue
        if c in COMPONENTS and repo(x.get("image") or "") in BASE_IMAGES:
            errs.append(f"{c}: base image {x.get('image')} with a mounted binary, not a component image"); continue
        images[key] = repo(x["image"]) + "@" + dig
    if errs:
        print("no lock: " + "; ".join(errs), file=sys.stderr)
        return 2
    # A green summary may predate a replaced or incomplete results file.
    limits = {h: int(cons[h]["memory.max"]) for h in COMPONENTS + ("pg", "redis")
              if h in cons and str(cons[h].get("memory.max", "")).isdigit()}
    containers = {c for c, key in HOP_KEYS.items() if key in images}
    components = containers.intersection(COMPONENTS)
    for h in components:
        if limits.get(h, 0) <= 0:
            print(f"no lock: missing or invalid memory.max for {h}", file=sys.stderr)
            return 1
    rp = os.path.join(run, "restarts.json")
    if not os.path.isfile(rp):
        print("no lock: missing restarts.json", file=sys.stderr)
        return 1
    restarts = json.load(open(rp))
    if not isinstance(restarts, dict) or not all(recorded_zero(restarts.get(c)) for c in containers):
        print("no lock: missing or nonzero restart count", file=sys.stderr)
        return 1
    peaks, measured = {}, []
    for line in open(os.path.join(run, "results.jsonl")):
        row = json.loads(line)
        name, result = row.get("rung"), row.get("result")
        if name in required:
            mem = row.get("mem")
            if (row.get("ticket_released") is not True or row.get("residual_files") != {}
                    or not isinstance(mem, dict) or not all(complete_sample(h, mem.get(h)) for h in components)):
                print(f"no lock: incomplete cleanup or memory evidence for {name}", file=sys.stderr)
                return 1
        if not isinstance(result, dict) or check(row, limits, restarts, flags=flags):
            print(f"no lock: missing or failed result for {name}", file=sys.stderr)
            return 1
        measured.append(name)
        for h, v in (row.get("mem") or {}).items():
            if not h.startswith("_") and h in COMPONENTS + ("pg", "redis") and isinstance(v, dict):
                p = v.get("peak_rung")
                if p is not None:
                    peaks[h] = max(peaks.get(h, 0), p)
    if measured != names:
        print("no lock: ladder results do not match the summary", file=sys.stderr)
        return 1
    lock = {"schema": "ai-gateway/compatibility-lock/v1",
            "generated": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "source": {"run_id": summary.get("run_id") or os.path.basename(os.path.normpath(run)), "verdict": "pass",
                       "rungs": names, "nightly": nightly,
                       "manifest_sha256": sha(os.path.join(run, "manifest.json")),
                       "summary_sha256": sha(os.path.join(run, "summary.json")),
                       "harness_git": (man.get("harness") or {}).get("git")},
            "images": images,
            "config_sha256": {k: v for k, v in (man.get("file_sha256") or {}).items() if v},
            "cap_bytes": cap,
            "peaks_bytes": peaks, "mem_limits_bytes": limits, "footprint": FOOTPRINT,
            "inline_limits_bytes": INLINE, "fallback_limits_bytes": FALLBACK}
    try:
        import jsonschema
        schema = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "compatibility-lock.schema.json")))
        jsonschema.validate(lock, schema)
    except ImportError:
        print("jsonschema not installed: lock written without schema validation", file=sys.stderr)
    with open(out, "w") as f:
        json.dump(lock, f, indent=2); f.write("\n")
    print(f"lock: {len(images)} images, {len(peaks)} peaks -> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
