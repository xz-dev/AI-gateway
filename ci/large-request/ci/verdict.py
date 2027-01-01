#!/usr/bin/env python3
"""Ladder verdict (task 8.2 skeleton): RUN/results.jsonl (rungs.py) -> RUN/summary.json + RUN/junit.xml; exit 0 = pass.

usage: verdict.py RUN_DIR RUNG...     (the rungs that were asked for; a rung with no result row fails)
Per row, as in the spec scenario "Ladder step passes":
  - HTTP: status 200, the response completed, and the mock got the body (sha equal, or every input item equal and
    the media parts equal: Sub2API adds top-level fields, so the whole-body sha differs on this chain);
  - explicit http-image-256m-plus-one only: complete named keeper 413 after the full chunked payload, no mock;
  - WS: rc 0, 2 turns completed, turn 1 items equal at the mock, turn 2 starts with the full turn 1 input
    and ends with the new input;
  - every hop: oom_kill delta 0, memory.peak during the rung >= 32 MiB under its memory.max (manifest.json);
    keeper is the documented D3 exception (REPORT2.md/REPORT3.md "D3 keeper exception"; hlib.py Mem.stat()
    keeper_criterion = anon + file_dirty + file_writeback + kernel): its memory.max is routinely reached by
    reclaimable bbolt-store page cache (inactive_file), so keeper is margin-checked on keeper_criterion, not
    raw memory.peak; AISIX uses the same working-set criterion under decision (a);
  - the ticket was released and no spool or ticket file remains;
  - no container restarted (RUN/restarts.json from ladder.sh).
Not checked yet (needs the production-RAM parent cgroup): MemAvailable >= floor."""
import json, os, sys
from xml.sax.saxutils import escape, quoteattr

MIB = 1 << 20
MARGIN = 32 * MIB
OVER_CAP = "http-image-256m-plus-one"
# ws_rung reserves 32 KiB + 1 KiB for continuation, except at the exact ticket boundary.
WS_RESERVE = 33792
DEFAULT_INPUT_BYTES = {
    "http-image-1m": MIB, "ws-image-1m": MIB - WS_RESERVE,
    "http-text-16m": 16 * MIB, "ws-text-16m": 16 * MIB - WS_RESERVE,
    "http-image-64m": 64 * MIB, "ws-image-64m": 64 * MIB,
    "http-image-256m": 256 * MIB, "ws-image-256m": 256 * MIB - WS_RESERVE,
    "http-small-16m": 16 * MIB, "http-tiny-16m": 16 * MIB,
}
NIGHTLY_INPUT_BYTES = {**DEFAULT_INPUT_BYTES, "http-image-1g": 1 << 30, "ws-image-1g": (1 << 30) - WS_RESERVE}


def check_input(row, res, expected):
    protocol, shape, _ = row["rung"].split("-")
    ws = protocol == "ws"
    gen = row.get("gen_turn1" if ws else "gen")
    comparison = row.get("compare_turn1" if ws else "compare")
    if (row.get("client_path") != "/v1/responses" or ws != ("completed_turns" in res)
            or not isinstance(gen, dict) or gen.get("shape") != shape):
        return [f"expected {protocol} {shape} input on /v1/responses"]
    # gen_small.py and gen_tiny.py only report shape and size through body().
    if shape in ("image", "text") and (gen.get("api") != "responses" or gen.get("ws") is not ws):
        return [f"expected {protocol} Responses generator"]
    if (not isinstance(comparison, dict) or any(type(n) is not int or n != expected
                                               for n in (gen.get("bytes"), comparison.get("client_bytes")))):
        return [f"expected {expected} generated and client file bytes"]
    if ws:
        timing = res.get("timing")
        first = timing[0] if isinstance(timing, list) and timing else None
        if (not isinstance(first, dict) or type(first.get("turn")) is not int or first["turn"] != 1
                or type(first.get("frame")) is not int or first["frame"] != expected):
            return [f"expected a turn 1 frame of {expected} bytes"]
    return []


def items_equal(c, *, continuation=False):
    if not isinstance(c, dict) or c.get("mock_saw") is not True:
        return False, "mock did not see the body"
    if continuation and (c.get("sha_equal") is not False or c.get("new_input_equal") is not True):
        return False, "missing or mismatched expanded continuation input"
    if c.get("sha_equal") is True:
        return True, "sha equal"
    i = c.get("input")
    if not isinstance(i, dict):
        return False, f"input not comparable: {i}"
    client, mock = i.get("client_items"), i.get("mock_items")
    if type(client) is not int or type(mock) is not int or client <= 0 or client != mock:
        return False, f"invalid input item counts: client={client} mock={mock}"
    if type(i.get("items_differ")) is not int or i["items_differ"] != 0:
        return False, f"{i.get('items_differ')} items differ (first {i.get('first_diff')})"
    if c.get("media_parts_equal") is False:
        return False, "media parts differ"
    return True, f"{i.get('mock_items')} items equal"


def memory_evidence(hop, sample, limit):
    raw = sample.get("peak_rung")
    selected, metric = raw, "memory.peak"
    if hop in ("keeper", "aisix"):   # Decision (a): reclaimable file cache is not capacity usage
        criterion = (sample.get("stat_max") or {}).get("keeper_criterion")
        if criterion is not None:
            selected, metric = criterion, "keeper_criterion"
    return {"raw_peak_bytes": raw, "metric": metric if selected is not None else None,
            "selected_bytes": selected, "limit_bytes": limit,
            "margin_bytes": limit - selected if limit and selected is not None else None}


def check_over_cap(row, res, limits, flags):
    cap = 256 * MIB
    fails = []
    if flags.get("NIGHTLY") == "1" or flags.get("CAP_BYTES") != str(cap):
        fails.append("over-cap rung requires the ordinary 256 MiB cap")
    gen = row.get("gen") or {}
    if (row.get("client_path") != "/v1/responses" or "completed_turns" in res or not isinstance(gen, dict)
            or gen.get("shape") != "image" or gen.get("api") != "responses" or gen.get("ws") is not False
            or any(type(n) is not int or n != cap + 1 for n in (gen.get("bytes"), res.get("payload_bytes")))):
        fails.append("expected exactly 268435457 generated and uploaded HTTP payload bytes")
    body = res.get("body")
    try:
        error = json.loads(body)["error"]
    except (ValueError, TypeError, KeyError):
        error = None
    if (res.get("status") != 413 or not isinstance(body, str) or len(body.encode()) != res.get("body_len")
            or res["body_len"] > 8192
            or not isinstance(error, dict) or error.get("code") != "request_too_large" or error.get("hop") != "keeper"
            or type(error.get("limit_bytes")) is not int or error["limit_bytes"] != cap):
        fails.append("expected complete keeper 413 request_too_large with limit_bytes 268435456")
    if (row.get("mock") != [] or (row.get("compare") or {}).get("mock_saw")
            or row.get("ticket_released") is not True or row.get("residual_files") != {}):
        fails.append("expected zero mock requests, ticket released and no residual files")
    keeper = (row.get("mem") or {}).get("keeper") or {}
    if (not limits.get("keeper") or memory_evidence("keeper", keeper, limits["keeper"])["margin_bytes"] is None
            or (keeper.get("events_delta") or {}).get("oom_kill") is None):
        fails.append("missing keeper memory or OOM evidence")
    return fails


def check(row, limits, restarts, *, flags=os.environ):
    fails, res = [], row.get("result") or {}
    if row.get("harness_error"):
        return [f"harness error {row['harness_error']}"]
    name = row.get("rung")
    if name in NIGHTLY_INPUT_BYTES:
        fails.extend(check_input(row, res, NIGHTLY_INPUT_BYTES[name]))
    if name == OVER_CAP:
        fails.extend(check_over_cap(row, res, limits, flags))
    elif "completed_turns" in res:   # WS
        if res.get("rc") != 0 or res.get("completed_turns") != 2:
            fails.append(f"ws rc={res.get('rc')} completed_turns={res.get('completed_turns')}")
        ok, why = items_equal(row.get("compare_turn1"))
        ok or fails.append("turn 1: " + why)
        ok, why = items_equal(row.get("compare_turn2_prefix"), continuation=True)
        ok or fails.append("turn 2: " + why)
    else:   # HTTP
        if res.get("status") != 200 or not res.get("completed"):
            fails.append(f"status {res.get('status')} completed={res.get('completed')} {str(res.get('body_head'))[:200]}")
        ok, why = items_equal(row.get("compare"))
        ok or fails.append(why)
    for h, v in (row.get("mem") or {}).items():
        if h.startswith("_") or not isinstance(v, dict):
            continue
        if (v.get("events_delta") or {}).get("oom_kill"):
            fails.append(f"{h}: oom_kill {v['events_delta']['oom_kill']}")
        lim = limits.get(h)
        evidence = memory_evidence(h, v, lim)
        if evidence["margin_bytes"] is not None and evidence["margin_bytes"] < MARGIN:
            peak, label = evidence["selected_bytes"], evidence["metric"]
            if label == "keeper_criterion":
                label += " (anon+file_dirty+file_writeback+kernel)"
            fails.append(f"{h}: {label} {peak // MIB} MiB > memory.max {lim // MIB} - 32 MiB")
    if row.get("ticket_released") is False:
        fails.append("ticket not released")
    if row.get("residual_files"):
        fails.append(f"residual files {row['residual_files']}")
    bad = {c: n for c, n in restarts.items() if n}
    if bad:
        fails.append(f"restarts {bad}")
    return fails


def main():
    run, asked = sys.argv[1], sys.argv[2:]
    rows = [json.loads(l) for l in open(os.path.join(run, "results.jsonl"))] if os.path.exists(os.path.join(run, "results.jsonl")) else []
    rows = [r for r in rows if "result" in r or "harness_error" in r]
    man = json.load(open(os.path.join(run, "manifest.json"))) if os.path.exists(os.path.join(run, "manifest.json")) else {}
    limits = {c: int(v["memory.max"]) for c, v in (man.get("containers") or {}).items() if str(v.get("memory.max", "")).isdigit()}
    rp = os.path.join(run, "restarts.json")
    restarts = json.load(open(rp)) if os.path.exists(rp) else {"<restarts.json missing>": 1}
    out = []
    for r in rows:
        f = check(r, limits, restarts)
        if r["rung"] == OVER_CAP:
            flags = man.get("flags") or {}
            if OVER_CAP not in asked or flags.get("CAP_BYTES") != str(256 * MIB) or flags.get("NIGHTLY") == "1":
                f.append("over-cap rung not explicitly requested under the ordinary manifest cap")
        res = r.get("result") or {}
        memory = {h: memory_evidence(h, v, limits.get(h)) for h, v in (r.get("mem") or {}).items()
                  if not h.startswith("_") and isinstance(v, dict)}
        peaks = {h: m["raw_peak_bytes"] // MIB if m["raw_peak_bytes"] is not None else None
                 for h, m in memory.items()}
        out.append({"rung": r["rung"], "pass": not f, "failures": f, "status": res.get("status", res.get("rc")),
                    "secs": res.get("secs"), "peaks_mib": peaks, "memory": memory})
    seen = {r["rung"].split("-gap")[0] for r in rows}
    for a in asked:
        if a not in seen or (a == OVER_CAP and not any(r["rung"] == a for r in rows)):
            out.append({"rung": a, "pass": False, "failures": ["no result row"]})
    verdict = "pass" if out and all(o["pass"] for o in out) else "fail"
    summary = {"run_id": os.path.basename(os.path.normpath(run)), "verdict": verdict, "nightly": os.environ.get("NIGHTLY") == "1",
               "cap_bytes": int(os.environ.get("CAP_BYTES", 256 * MIB)), "asked": asked, "restarts": restarts, "rungs": out}
    json.dump(summary, open(os.path.join(run, "summary.json"), "w"), indent=1)
    nf = sum(not o["pass"] for o in out)
    with open(os.path.join(run, "junit.xml"), "w") as x:
        x.write(f'<?xml version="1.0" encoding="UTF-8"?>\n<testsuite name="capacity-ladder" tests="{len(out)}" failures="{nf}">\n')
        for o in out:
            x.write(f'  <testcase classname="ladder" name={quoteattr(o["rung"])} time="{o.get("secs") or 0}">')
            if not o["pass"]:
                x.write(f'<failure message={quoteattr("; ".join(o["failures"])[:500])}>{escape(json.dumps(o["failures"]))}</failure>')
            x.write("</testcase>\n")
        x.write("</testsuite>\n")
    for o in out:
        print(f"{'PASS' if o['pass'] else 'FAIL'} {o['rung']}: status={o.get('status')} secs={o.get('secs')} {'; '.join(o['failures'])}")
    print(f"verdict {verdict}: {len(out) - nf}/{len(out)} rungs pass -> {run}/summary.json, junit.xml")
    return 0 if verdict == "pass" else 1


if __name__ == "__main__":
    sys.exit(main())
