# Large-request capacity ladder

CI harness for the large-request capacity work (OpenSpec `large-request-capacity`, milestone 3 task 8.2). Lives in
`ci/large-request/`, checked out whole: `ci/ladder.sh` next to its support files (`hlib.py`, `rungs.py`,
`manifest.py`, `gen*.py`, `s2a_setup.py`, `cfg/`, `mock/`, `wsclient/`).

## What it checks

`ci/large-request/ci/ladder.sh` keeps the original PR gate: `keeper -> bridge -> Sub2API -> AISIX -> CPA -> mock`,
using `ci/compatibility-lock.json`, the CI per-hop memory limits and no swap. It runs HTTP and WebSocket
rungs at 1, 16, 64 and 256 MiB on every pull request and non-nightly `workflow_dispatch`.
`NIGHTLY=1` alone merges `ci/compose.full-stack.yaml`, uses `ci/nightly-compatibility-lock.json`, and adds the
three missing hops: `firewall -> keeper -> bridge -> Sub2API -> apisix-models -> AISIX -> CPA -> Squid -> mock`.
It runs the same ladder plus both 1 GiB rungs. A rung passes when:

- the generator and client file sizes match the expected HTTP body or first WS frame. For WS, the client
  must also report that payload size for turn one. `ws-image-64m` uses exactly 64 MiB. The other default
  and nightly WS rungs reserve 33,792 bytes from the named size for continuation;
- the mock received the same body or the same input items in order, with equal item counts. For WS turn two,
  the expanded input must start with the complete first input and end with the new input. The two parts must
  not overlap. The previous output can appear between them. A matching hash of the unexpanded template
  does not pass. Neither the first frame size nor the mock body size proves the exact expanded size at Keeper;
- no hop's memory exceeded `memory.max − 32 MiB` (`ci/verdict.py`); keeper is the documented D3 exception — its
  `memory.max` is routinely reached by reclaimable `bbolt`-store page cache, so it is margin-checked on
  `anon + file_dirty + file_writeback + kernel` (`hlib.py`'s `keeper_criterion`), not raw `memory.peak`;
  AISIX uses the same working-set criterion as keeper under decision (a). If the working-set sample is missing,
  the check uses the raw peak instead;
- no measured hop reported an `oom_kill`;
- the capacity ticket was released and no spool or ticket file remains;
- no container restarted.

A nightly scheduled run (`cron: 17 2 * * *`, or `workflow_dispatch` with `nightly: true`) adds the 1 GiB rungs on
the extended throwaway stack only — the production request cap stays 256 MiB. That step is `continue-on-error: true`
while hosted-runner capacity is being established. Admission prechecks require MemAvailable ≥ 1216 MiB and
ledger-filesystem free space ≥ 12 GiB (D7: about 8 GiB of spool plus room for the keeper store). Before each container
group, the script records `free -m` and `uptime`, and waits up to 30 minutes for MemAvailable ≥ 4 GiB and
1-minute load ≤ 12. A failure preserves the original assertions and exact precheck numbers; it is not a pass.
Ledger, spool, run output and generated bodies live on real disk under `/var/tmp`, never `/tmp`; generated
bodies are removed between rungs. Production keeper/bridge/Sub2API/AISIX/CPA caps stay at 256 MiB.
The nightly changes all their caps together to 1073741824 bytes and both APISIX body limits to `1024m`, with
request buffering off. The PR gate does not start the APISIX/Squid extension. No production configuration is modified.

## Checking the HTTP body limit

Run `./ci/ladder.sh http-image-256m-plus-one` from `ci/large-request/` on the ordinary throwaway stack only.
This diagnostic sends a chunked request to Keeper. It counts 268,435,457 payload bytes written by the client,
excluding chunk framing. A `Content-Length` header refusal does not exercise this path. The diagnostic requires
a complete JSON 413 with `code: request_too_large`, `hop: keeper` and `limit_bytes: 268435456`, no mock
request, and the usual resource and cleanup checks. It is not a nightly rung: the nightly cap is 1 GiB.

## How the lock gates a deploy

Both locks under `ci/large-request/ci/` record the tested images by digest, config hashes and memory peaks.
The `k_disk` / `k_mem` / `k_skel` footprint factors are declared values, not new measurements.
See the [lock schema](../ci/large-request/ci/compatibility-lock.schema.json).
`ci/lock_from_manifest.py` reads `manifest.json`,
`summary.json`, `results.jsonl` and `restarts.json`. A passing verdict covers the selected rungs only. A lock requires all ten
default rungs to pass, plus both 1 GiB rungs for a nightly lock. A repeated rung or an expected refusal cannot
replace a missing success. The generator checks the mode, cap and recorded rung names, then checks the raw
results again. It rejects older WS results that lack the `new_input_equal` check. Each required rung needs
a raw peak, a positive memory limit and a zero `oom_kill` delta for every measured hop (five ordinary,
eight nightly). The ticket must be released and the residual file
inventory must be empty. A failed inspection is not an empty inventory. All containers, including the mock,
PostgreSQL and Redis, need a recorded restart count of zero.

## Select the inputs before a run

Run only on a disposable, isolated host. Check the image digests and the AISIX resource file separately.
The ladder selects images from the input lock. It does not restore the configuration or runner that produced it.
Paths below are relative to `ci/large-request/`.

| Mode | Image variable and default | AISIX variable and default |
| --- | --- | --- |
| Ordinary | `LOCK` → `ci/compatibility-lock.json` | `AISIX_RES` → `cfg/aisix-resources.yaml` (v2) |
| `NIGHTLY=1` | `NIGHTLY_LOCK` → `ci/nightly-compatibility-lock.json` | `NIGHTLY_AISIX_RES` → `cfg/aisix-resources.v1.yaml` (v1) |

Nightly ignores both ordinary overrides. The two checked-in locks are historical baselines, not a matched
release pair. Use the resource format required by the selected AISIX image. Inspect the actual file bytes,
not just the Git revision. For target acceptance, verify every intended image, resource hash, readiness check
and isolation setting before starting the stack.

For example, [run 52345180819](https://github.com/xz-dev/AI-gateway/actions/runs/52345180819) used
[the CPA release harness at `12796300`](https://github.com/xz-dev/AI-gateway/tree/12796300885b9748143994b458e8421a7b2f23f4/ci/large-request/ci).
It prepared the launch inventory from baseline `6f3bde9d…` by changing only CPA to `3517b6c9…`.
Its guard required authenticated model listings from the mock to CPA and from Sub2API to AISIX.
DNS and TCP checks were diagnostic. The resulting lock `65fb54a2…` is evidence of that run. Using its
images with the ordinary ladder does not reproduce the release guard.

## Generate a candidate lock

Use a fresh run directory. Do not select the latest directory from a shared runner or overwrite a tracked lock.

```bash
(
  set -eu
  cd ci/large-request
  unset LADDER_FS
  root=$(mktemp -d /var/tmp/ai-gateway-ladder.XXXXXXXX)
  NIGHTLY=0 RUN_ROOT="$root" PFX="ladder-$$" COMPOSE=podman-compose \
    LOCK="/absolute/path/to/ordinary-input.json" AISIX_RES="/absolute/path/to/ordinary-resources.yaml" \
    ./ci/ladder.sh
  runs=("$root"/*/)
  test "${#runs[@]}" -eq 1 && test -f "${runs[0]}manifest.json" || exit 1
  python3 ci/lock_from_manifest.py "${runs[0]}" "$root/compatibility-lock.candidate.json"
)
```

On an ordinary green run the CI workflow uploads the candidate as
`compatibility-lock-candidate-<run id>`. Promoting it is a separate reviewed change.

## Run the nightly ladder

```bash
(
  set -eu
  cd ci/large-request
  unset LADDER_FS
  root=$(mktemp -d /var/tmp/ai-gateway-nightly.XXXXXXXX)
  NIGHTLY=1 RUN_ROOT="$root" PFX="nightly-$$" COMPOSE=podman-compose \
    NIGHTLY_LOCK="/absolute/path/to/nightly-input.json" NIGHTLY_AISIX_RES="/absolute/path/to/nightly-resources.yaml" \
    ./ci/ladder.sh
)
```

Passing only `http-image-1g ws-image-1g` runs a diagnostic subset. It cannot produce a nightly lock.
The workflow attempts to upload available summaries, JUnit, per-rung samples, manifests, `restarts.json`
and container logs even on failure. An early exit may leave some files missing. Nightly does not publish
a candidate lock. Both APISIX roles must use the same digest. A new Squid build does not update the lock.

## Differences from the full-chain harness

- Squid is a plain HTTP forward proxy in front of the mock, **without TLS bump**. This measures request-body
  streaming and the unlimited Squid body cap, not TLS, certificate trust, bumped-provider policy or DNS behavior.
  Its published production image runs Squid directly, without the unneeded unbound/CA entrypoint machinery.
- The production Squid image is now published to GHCR and digest-pinned for CI; production builds it locally.
- One throwaway Compose network replaces production relays and network boundaries. Production APISIX routes
  and Lua stay in use, but listeners/DNS/trusted-client addresses are rendered for CI, the front upstream points
  directly to keeper, and unused catalog upstreams point to the mock. Catalog behavior is not tested.
- The separate keepalive hop and production-RAM parent cgroup are not reproduced. The Compose files set
  per-hop limits and disable swap. They do not establish parity with a live deployment. The harness records
  Sub2API `s2a_off_list`; the ordinary verdict does not require zero. Check this count separately.

## M3 local verification

Initial extended-stack smoke `20261109T093222Z-1856775` passed both 1 GiB rungs (39.757 s HTTP / 86.7 s WS;
keeper D3 criterion 45 MiB, `off_list=0`, OOM/restarts zero), before the CPU-quota correction below.

### AISIX worker-count correction

The first full-stack 256 MiB regression attempt failed `http-tiny-16m`: AISIX reached 512 MiB (484 MiB anon)
against the unchanged 480 MiB margin bound, without an OOM kill. Inspection found the nightly compose omitted
production's `cpus: 1.0`; AISIX's thread-per-core mode consequently started 20 workers on this host rather than
one. Its `worker_threads()` uses `available_parallelism()`, including the cgroup CPU quota. A subsequent
five-hop-only regression reproduced the same 512 MiB tiny-rung peak, proving that the extra
hops were not required to trigger it. The cause was missing production CPU quotas, not APISIX body buffering;
the oversized thread-per-core worker pool can retain multiple allocation-heavy small/tiny-request heaps.
Both stacks now match production CPU quotas for every constrained service, including AISIX 1.0,
Sub2API 1.5, CPA 1.75, keeper/bridge 0.5, PostgreSQL 1.0, Redis 0.5; nightly firewall/models 1.0 and Squid 0.5.
AISIX's memory limit remains 512 MiB and all assertions remain unchanged. The unit test compares these
quotas to the production Compose template. The PR stack retains its original five-hop topology and pinned images.

Isolating the AISIX quota correction in run `20261109T094940Z-2094385` gave 12/12 passes: readback showed
`cpu.max=100000 100000` and only worker 0, and its tiny-rung peak fell from 512 to 445 MiB (414 MiB anon).

With **all** CPU quotas aligned, PR run `20261109T100118Z-2386210` passed 10/10; the full nightly run
`20261109T100328Z-2484208` passed **12/12**. Final 1 GiB HTTP/WS timings were 50.729 s / 105.0 s; peak MiB
maxima across those two rungs were keeper 384 (D3 criterion 61), bridge 20, Sub2API 59, AISIX 163, CPA 96,
firewall 60, apisix-models 67, Squid 24. Keeper's D3 criterion leaves 323 MiB headroom; the smallest other-hop
headroom is apisix-models at 61 MiB, both exceeding the unchanged 32 MiB margin. AISIX tiny-rung peak was
440 MiB (72 MiB headroom). All OOM/restart/off-list/release assertions passed and no spool/ticket residue
remained. Generated bodies were removed between rungs. The separate nightly lock was generated and
schema-validated from this final green 12-rung run; the original PR image lock remains unchanged.
