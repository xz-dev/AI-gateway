# Versioned catalog delivery — 2027-01-01 UTC

## Transfer and compatibility

A Pi refresh parsed one 5,542,089-byte JSON document (547 entries, 529 registered). The measurements below use the same decoded bytes in memory. The times are single local runs, not front-door latency or server CPU budgets.

| Encoder | Bytes | ms |
| --- | ---: | ---: |
| gzip 6 | 1,170,925 | 62 |
| gzip 9 | 1,108,498 | 156 |
| Zstandard 3 | 108,009 | 97 |
| Zstandard 6 | 82,776 | 10 |
| Zstandard 12 | 65,080 | 30 |
| Brotli 4 | 70,181 | 21 |
| Brotli 6 | 62,671 | 22 |
| Brotli 9 | 60,615 | 45 |

Brotli 6 saves 94.6% of the gzip 6 bytes. Quality 9 saved only another 2,056 bytes at twice the measured cost. Use the bundled Brotli encoder with a 22-bit window, without replacing the global plugin list. Encode only eligible final bodies up to 8 MiB, after checking authorization and validators. Keep gzip and identity. The client need not maintain a dictionary.

The isolated APISIX 3.20.0 wire suite passed against both the tracked front and a minimal patch to the deployed baseline. The latter does not include the development intersection cache, so the unchanged source made full reads rather than returning internal 304s. A bodyless Sub2API denial initially produced 502 on the old front. Handling that 401 before reading its body restored the opaque 404. Both paths passed decoded equality, encoding preferences and refusal, 304/412 precedence, and denial. Plain lists, diagnostic refresh, incremental SSE and body-limit controls passed.

The installed Pi 1.12.0 xz build 561 offered `br, gzip, deflate, zstd` to a local HTTPS fixture. A Brotli 200 and a conditional 304 succeeded. A truncated response and a stalled response each returned nonzero without changing the cached row or check time. An opaque 404 removed the row. Separate offline 560 and 561 processes restored 529 rows from the same compatible snapshot. In an isolated offline test a running parent with the old provider had 529 registered models and started a private child. Replacing only the test snapshot with the same account's new scope left the parent model selected but cleared all 529 entries on the next child refresh. The new provider kept all 529 entries and started both children. Reload parents that still hold the old provider.

## Operational baseline

Before activation an authorized probe of the versioned `/v1/models` returned gzip 200 after 17.019 s to headers and 35.869 s total. The versioned `/models` probe timed out reading the body at 45 s. A 15 s warm deadline can expire before any body arrives; compression alone cannot fix this. An inference smoke succeeded. No temporary credentials were issued.

## Production verification and rollback

The first 5/5/5 sample and a subsequent ten-minute window (6–10 connections) deferred activation without a write. The operator then approved a graceful reload with existing connections and a possible reconnect after the 240 s worker drain. The final samples were 7/7/7. The controller verified the running baseline, reviewed two mounted-file diffs, acquired the component lock, saved protected backups, rewrote the Lua and route files in place, tested the configuration and gracefully reloaded only the front. At 08:13:30 UTC the two file hashes matched inside and outside the container, Compose was unchanged, and all 50 container identities, start times and restart counts matched. The lock was released. The component preview reported 66 OK, 0 changed, no activation. Health and post-reload inference passed. Interruption duration was not measured.

| Versioned path | Front 200 bytes | Client decoded bytes | Entries | Conditional response |
| --- | ---: | ---: | ---: | --- |
| `/models` | 78,195 | 7,019,999 | 547 | 304, zero body |
| `/v1/models` | 62,625 | 5,542,817 | 547 | 304, zero body |

Both public 200s reported `br`, weak validators and encoding variation. Both plain lists returned 582 entries; the public client observed Zstandard while the isolated front did not encode plain lists. A fresh default-extension CLI with a temporary store returned 529 rows in 24.835 s (exit 0), matching the original ordered model IDs and scope, with an ETag. Two warm forced runs hit the deadline and returned 529 cached rows (exit 1, check time unchanged). The first public versioned `/v1/models` probe failed before headers despite a front 200 and a tunnel cancellation. A later success took 17.399 s to headers and 0.570 s to read the body. For the corresponding 13.508 s front request, Sub2API logged 13.124 s. Even the 8.578 s front 304 included 8.256 s at Sub2API. These observations identify a significant pre-transfer delay, not the cause of every transport failure.

For a change-caused health, inference, isolation or membership regression, acquire the component lock, verify the active files still match this deployment, and restore both original files from the protected catalog transaction under `.ai-ops-state/` in place. Test and gracefully reload the front. Repeat the identity, health, authorized catalog and inference checks before releasing the lock. Do not deploy the public template over the private configuration.
