# Catalog CLI revocation and release boundaries — 2026-12-31 UTC

The installed Pi `1.12.0-xz.560.1.g23af2908` recognized `--refresh --list-models`. An isolated real subprocess with companion `ff076479` made exactly one loopback request on a forced cold refresh. The companion's CLI test and 23 catalog/store tests passed. No operator home or provider credentials were used.

The two-plane rehearsal used the local `ci/test-catalog-chain.sh` topology with the Node distribution mounted read-only at its required interpreter location. The synthetic tap used one disposable home per peer per front. No stalled-transfer timing run or pressure test was made. Both the current front and the previous `bfdb558` handler showed:

- Cold: two rows, one request. Warm: two rows, no request. Unchanged: HTTP 304, no compile, zero delivered bytes. The current front avoided the 343-byte source body; the previous front fetched it.
- After narrowing, only `codex/b` was visible. Delivering 58 of 116 bytes failed refresh, retained that row and did not compile. The following offline subprocess still showed exactly that row without a request.
- Explicit denial returned 404, showed zero rows and made no source request. Two independent offline restarts returned zero rows without requests or compilation. No-tag and unconditional controls also showed zero rows on denial.
- Historical negative control `004e107` still displayed one revoked row on both fronts, so the combined harness correctly exited 2. It is not a rollback choice. `849be035` already supports validators and cannot stand in for that historical no-validator client.

This is not a replay of the original default extension set. The installed host still passes only `signal` to model-store writes and deletes; auto-retry notifications provide no previous-response ownership proof. Neither cross-registry compare-and-set nor automatic replay after committed output is inferred from this result.

## Image defaults

Production selectors are separate from the fresh-install capacity lock. The intermediate branch with newer defaults failed the topology check. Restoring each branch's qualified image references, without changing either compatibility lock, passed all 14 topology tests in clean checkouts. Never copy a production image pin into the capacity lock without its own qualification.
