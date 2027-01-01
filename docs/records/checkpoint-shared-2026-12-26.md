# Verified Keeper history across SSE and WS — 2026-12-26

Companion `6952d13` and `b914f87` add opt-in shared history selection. The [historical control](checkpoint-baseline-2026-12-26.md) remains unchanged in meaning. No client installation, production change, live inference, dependency upgrade or migration was part of this run.

## Reproduce locally

Use the [baseline setup](checkpoint-baseline-2026-12-26.md#reproduce) with the companion at `b914f87`, relay `926a185` and Keeper `55044af`. Run both commands on isolated dependencies per host:

```sh
home=$(mktemp -d /var/tmp/checkpoint.XXXXXXXX)
for mode in --shared ''; do
  env -i PATH=/usr/bin:/bin TMPDIR="$home" HOME="$home" PI_OFFLINE=1 \
    timeout 50 /usr/bin/node ci/checkpoint-baseline.mjs "$PEER" "$KEEPER" "$RELAY" $mode || exit 1
done
```

Only the shared run sets `OPENAI_API_EXTENSION_CHECKPOINT_BASE_URL` to its own ephemeral relay. Each create compares Pi's full prepared request, the actual POST or WS frame and Keeper's expanded upstream request. All `input` byte counts below use compact UTF-8 JSON before compression. A hit must send only the suffix; neither a parent field nor an altered setting can reach the origin in its place. Tool results are supplied data. An execution trap on the tool declaration was never invoked.

## Results

Both `stream` and `streamSimple` ran on each host. Each row below combines the two methods. Every case made one client create, one origin create and no GET. Explicit SSE made no upgrade. Warm WS required no new upgrade.

| Pi host | Shared client / origin | Exact expansions | Parent hits | WS upgrades | Default client / origin |
| --- | ---: | ---: | ---: | ---: | ---: |
| Published 1.10.0 | 74 / 74 | 74 | 48 | 36 | 14 / 14 |
| Fork `a499f530ec` | 74 / 74 | 74 | 48 | 36 | 14 / 14 |
| Locked 0.84.2 | 74 / 74 | 74 | 26 | 36 | 14 / 14 |

The original fork dependency link disappeared before the final run. The fork row uses a new isolated archive of `a499f530ecdca28ea9eac40d38d2745f599cc851`, its lockfile, offline `npm ci --ignore-scripts`, cached generated provider data accepted by that revision's `check-model-data.ts`, and unbundled TypeScript package builds. This tested the imported provider packages, not a packaged Pi release.

- Both 1.10.0 hosts used all four source/destination pairs. A stored text parent reduced 334 bytes to 65. The next stored turn represented full history, reducing 549 to 66. Removing the latest local ID retained the earlier parent, sending 280 of 549 with `store:false`. This did not publish another parent. A separate provider test omitted the ID on the wire.
- On 0.84.2 an explicit SSE seed lacked observable terminal evidence. It was **not** counted as an SSE parent. Stored WS text parents worked on both transports. Tool-call replay lost `status: completed` on this host: the shared selector sent the full 411 bytes, not the non-equivalent 432-byte expansion. With shared policy off, all three hosts reproduced the baseline, including the four known non-equivalent tool expansions on 0.84.2.
- On 1.10.0 a tool result after the split sent 86 of 432 bytes. With a second complete intervening call and result it sent 402 of 748. Keeper restored both call/result pairs in order, once each. The locked host sent its full 706-byte two-call representation.
- Changing the outgoing model and settings with stable encoded history preserved the parent. Changing the SDK target itself rewrote the historical message ID (334 to 323 bytes); that control sent full input. Individual setting changes, expired and malformed descendants, replaced reasoning and changed call IDs were also checked locally. An older compatible ancestor won where present.

## Cost and safety

For 300 turns on the actual wire, a recent hit, distant hit (299 turns back) and miss sent 65, 64,684 and 64,953 bytes respectively, each against the same 64,953-byte input. Each cost one POST. The separate SDK-independent 300-turn microbenchmark in `tests/shared-checkpoints.test.ts` used a different 63,943-byte input. Medians of three local runs: 8.268 ms for a recent hit (73 bytes), 0.338 ms for a distant hit (61,863 bytes), 7.722 ms for 24 misses (63,943 bytes). The distant fixture hashes only the short candidate prefix. These are local planning costs, not provider token, latency or billing savings.

The integration tests reproduced a strict-WS ancestry loss, reuse of a rejected parent after cooldown and ambiguous errors authorizing repair. The corrected paths retain full ancestry, exclude the rejected parent in the session and fence ambiguous replies. A lost compressed full repair previously sent a third POST through codec fallback. The final regression observed exactly one delta and one full repair. A retained continuation interrupted after output used one POST and one cursor GET, not another generation. Failed, aborted, partial and missing-ID responses did not publish checkpoints. Diagnostics checked transport, relative distance, counts, bytes, bounded reasons, session isolation and redaction.

Fifteen companion suites including real local retention, SDK parity, Responses contract, compression and network recovery: 579 passed, 7 skipped, 0 failed. The seven require `prepareRequest`; they and all 15 shared-provider tests passed on the rebuilt fork. Published 1.10.0 passed the 15 and skipped the seven. The v2 kernel passed strict type checking. Ad hoc strict checking of the entry point and durable-provider suite reported the same 36 diagnostics as `ed41b04` (ignoring line and column changes), not a clean project type check.

Gateway `openspec validate --all --strict` passed 28/28. Unset the variable to restore v1 behavior. V1 ignored v2 metadata; existing history remained readable without conversion. The official Open Responses compliance suite was not available in the offline fixtures. Local wire checks and SDK tests are not a substitute for that gate.
