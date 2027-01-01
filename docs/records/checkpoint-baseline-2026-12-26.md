# Completed-history checkpoint baseline — 2026-12-26

This is a measurement of existing behavior, **not** a new selection policy. Gateway fixture `ci/checkpoint-baseline.mjs` (`f251fca`) uses companion `7014e65`, relay `926a185` and Keeper `b251c57`. The companion declares `@earendil-works/pi-ai` and `pi-coding-agent` peers `^0.84.2 || ^1.0.0`. Tested: locked 0.84.2, published 1.10.0 and downstream `a499f530ec` (reports 1.10.0). Existing OpenAI Node 6.40.0 and ws 8.21.3 carried both streaming POSTs and WS creates. No new package, client patch or live provider.

## Reproduce

Use fresh copies of `git archive 7014e65` including `tests/fixtures/wire-decode.ts`. Use the companion's locked dependencies. For each additional host, substitute only that copy's `node_modules/@earendil-works` directory with a link to the matching host peers. Do not change a shared install. Set `PEER` to one copy, and `KEEPER` and `RELAY` to the two local Go executables. Repeat per host with Node 26.15.1:

```sh
home=$(mktemp -d /var/tmp/checkpoint.XXXXXXXX)
env -i PATH=/usr/bin:/bin TMPDIR="$home" HOME="$home" PI_OFFLINE=1 \
  timeout 25 /usr/bin/node ci/checkpoint-baseline.mjs "$PEER" "$KEEPER" "$RELAY"
```

The probe observes the full SDK payload before planning, the SDK WS send or decoded POST, and the synthetic origin behind the real relay and single-upstream Keeper. It compares ordered JSON items, opaque reasoning, call and item IDs, escaped arguments, result text, and all prepared settings against the forwarded request. The generated result is fixture data. No tool is executed. No retention offer, storage override, inference service, or private session is used. The relay matters: a preliminary direct-to-Keeper run on stock 1.10.0 saw a Zstd POST return 400 and an identity retry return 200. The table measures the normal decoding path, not that direct route.

## Results

Both `stream` and `streamSimple` gave the following results independently. Values are UTF-8 bytes of compact JSON `input` only, before compression. Each row cost **one client create and one origin create**, no GET. Each WS row used one new connection, each SSE row used one POST and zero upgrades. Each host produced 14 creates on each side, 10 upgrades and 4 POSTs. Total: 42 creates on each side, 30 upgrades and 12 POSTs. No warm-socket comparison.

| Case | Sent items | Parent | `store` | Stock and fork: sent / full / upstream | Locked: sent / full / upstream |
| --- | ---: | --- | --- | --- | --- |
| WS seed, returns tool call A | 2 | none | true | 120 / 120 / 120 | 120 / 120 / 120 |
| WS opt-out, with tool result | 5 | none | false | 432 / 432 / 432 | 411 / 411 / 411 |
| Explicit SSE, A intact | 5 | none | false | 432 / 432 / 432 | 411 / 411 / 411 |
| Cached WS, A intact, returns B | 1 | A | true | 86 / 432 / 432 | 86 / 411 / 432 |
| Cached WS, B intact | 1 | B | true | 65 / 646 / 646 | 65 / 625 / 646 |
| Cached WS, B lacks ID | 7 | none | true | 646 / 646 / 646 | 625 / 625 / 625 |
| Explicit SSE, B lacks ID | 7 | none | false | 646 / 646 / 646 | 625 / 625 / 625 |

The missing-ID control deletes only B's `responseId` from a local clone, not its checkpoint or any encoded item. It does not simulate the server omitting the ID on the wire. `checkpointCandidate` finds A before B exists but returns no candidate with that clone. The positive controls used A and B over cold WS. Explicit SSE did not use A even with its ID present. The SDK encoded the leading prompt as a historical developer item, not a free-standing generation option.

**Four non-equivalent expansions:** On 0.84.2 both WS hits in each entry point retained `status: "completed"` from the origin's function call. Pi omitted that field when it rebuilt the full request. The 21-byte difference is in the history, not in a tool definition. The fixture asserts `exact: false` and fails on any other difference for those rows. The other 38 comparisons were exact. This is a baseline pass, not approval to reuse that prefix. Do not strip the field or assume semantic equivalence in a new planner.

## Scope still open

The separately maintained companion owns selection (`src/checkpoint-adapter.ts`, `src/response-checkpoints.ts`), transport planning (`src/responses-websocket-fetch.ts` and `index.ts`) and diagnostics. A separate client change needs authorization. Tasks 2–4 still require active-branch selection, compatible suffixes, failure controls, all four transport pairs, diagnostics and long-branch measurements. This test does not establish shared-store policy, host-wide compatibility, live recovery, billing savings or rollout readiness.
