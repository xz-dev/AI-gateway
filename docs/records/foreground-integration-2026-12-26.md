# Foreground Responses: local end-to-end controls, 2026-12-26

Only same-invocation retrieval was exercised. No production traffic, Pi release, submodule pin update or rollout. Local candidates: Keeper `b251c57`, keepalive proxy `main` `926a185`, companion extension through `f460e2a`. Use the actual companion provider with its locked Pi AI and coding-agent packages (0.84.2), both `stream` and `streamSimple`, a TCP fault injector, the two Go binaries and a synthetic HTTP/WS origin. This is not a real outer Pi retry.

## Reproduce

Build each binary in its checkout with `GOPROXY=off go build -o <absolute-output> .`. In the companion checkout set `KEEPER_TEST_BINARY` and `RELAY_TEST_BINARY` to the absolute executable paths. Use a clean HOME, system Node/npm, and no credentials or proxy settings. For the legacy-client rollback control, extract `git archive 004e107` in an isolated directory with that revision's dependencies and set `RETENTION_TEST_OLD_CLIENT` to its absolute `index.ts` path.

```sh
node --test tests/foreground-retention.test.ts
node --test --test-concurrency=3 --test-timeout=42000 tests/foreground-retention.test.ts tests/recovery-observability.test.ts tests/network-recovery.test.ts tests/response-replay-ownership.test.ts tests/transport-owner.test.ts tests/durable-provider.test.ts tests/checkpoint-cooldown.test.ts tests/websocket-transport.test.ts
```

## Results

- With a trusted endpoint and eligible storage, the client accepted events through 42, lost part of 43, and issued a single authenticated `GET` with `starting_after=42`. Explicit SSE created once by POST. Auto created once by WS. Both resumed as `SSE/recovery` with no replacement create, one visible text sequence, one terminal and five synthetic usage tokens. Strict WS made no GET. A separate parser test accepted a byte-identical duplicate 42 and rejected conflicting duplicates, gaps, mismatched IDs and redirects.
- Without `onPayload`, both entry points used `store:false` for explicit SSE. No offer, no acknowledgement, no GET. Auto used `store:true` under the existing checkpoint policy, negotiated, and resumed. The trusted URL alone does not enable storage. `/provider-info` separates offer decision, header evidence, actual GET, transport change and final result. Observing unsolicited headers is not authorization.
- The early-terminal variant lets the relay finish before it cuts delivery to the client. SSE and auto each lost both success and failure on `f8cc0ec`. All four controls passed on `b251c57`. The bounded recent-terminal list is eligible for eviction before live work. It does not occupy an active task slot or extend the deadline on reread. Live and recent data together count toward 2 operations and 8 MiB per owner, 8 operations and 16 MiB globally. The fake clock verifies expiry, cancellation and pinned-reader charges; these are not RSS measurements.
- A controlled clock gave the shared plugin budget three waits, bases 1/2/4 seconds plus one sample each in 0–500 ms. Exhaustion produced one create and three failed GETs, not a new inference. Caller abort or deadline during the first wait made no GET. No second retry policy was added.
- Local rollback: clear the client's opt-in for **new** requests. Let the negotiated stream finish, or cancel it with its operation proof before stopping Keeper. Do not restart Keeper to drain; process exit loses all pending state. A new Keeper with retention off accepts ordinary traffic without confirming offers. Three separate runs (drain, cancel, Keeper off) with old client `004e107` and the current provider each saw exactly three creates for three intended calls, no recovery GET, and only the cancel case revalidated a cancel. The old client and the disabled new client sent no offer. No production setting was changed.

## Transport and ownership recheck

Rebuilt Keeper `b251c57` and relay `926a185` from clean checkouts. `go version -m` reported the named revisions and `vcs.modified=false`. With the old client extracted from `004e107` and installed with `npm ci --offline --ignore-scripts`, the three rollback controls above passed again. Clearing the opt-in prevents new offers; it does not stop a negotiated producer. Only the authorized cancellation run stopped that producer early.

With these binaries, the following loopback checks passed (16 Go results including subtests, 8 Node tests). The extension tests ran against the source subsequently committed as `a9cf461`. Set the two binary paths as above.

```sh
# Keeper
GOPROXY=off go test -race -count=1 -timeout=35s -run 'TestForeground(OperationBinding|AdmissionAndJournalCaps|OfflineFailureAndRestart|WSRetainsOriginalProducer|WSOrdinaryReuse|PartialToolReplay)' .
# Companion
node --test --test-name-pattern='auto reports actual SSE|WS handshake (401|403)|explicit WebSocket transports|auto live: cut|websocket live: cut' tests/websocket-transport.test.ts tests/transport-owner.test.ts tests/foreground-retention.test.ts
```

Before dispatch, a 426 upgrade rejection produced one HTTP create. A 401 or 403 produced no fallback. After a retained WS create, both provider entry points used GET only. Strict WS did not downgrade. Operation proof and owner checks prevent sibling reads and cancellation. Leave retention off by default. These controls cover the local transport and server gates, not a second invocation.

The [host identity trace](foreground-retry-identity.md) shows why the outer gate stays closed: scheduling, a context omission and a matching prompt do not authorize a particular provider call. Cancellation can leave the same omission. No verified tool-effect or usage transfer exists for a new parser. The +90 and +301 outer cases therefore remain unverified; do not enable a pending claim or start another generation on this evidence.

## Gates

Keeper: `go vet ./...`, Go race 417 passing including subtests on the final run. An earlier package run exited nonzero without a retained failure detail; the next two passed. Relay: Go race 295 passing including subtests and the SDK header probe passed on the rebuilt binary. Extension: 408 passing, 7 capability skips, 0 failures in the eight-file run at `f895a74`; skipped cases require `prepareRequest`. One earlier run hit a transient connection error in the ownership fixture; the isolated check and final full rerun passed. The three rollback cases also passed separately after adding the legacy client at `f460e2a`. Strict gateway OpenSpec validation is a separate check.

Still open: real AgentSession and pi-retry ownership across invocations, verified reconstruction of already visible tool effects, +90/+301 retry scenarios, other host versions and memory under a constrained deployment. Do not infer permission to regenerate from 404, a network error or matching input. No cross-call claim is enabled. Production approval is separate.
