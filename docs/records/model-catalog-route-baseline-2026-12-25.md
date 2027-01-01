# Versioned catalog route baseline — 2026-12-25

Local trace of the existing front intersection before any new cache. No production call, no credential, and no catalog body was kept. The route is `GET /v1/models?client_version=` in `services/firewall/apisix/lua/model_list_intersection.lua`: one admission slot, then the entitlement leg, then the model-catalog leg, then filter and ETag. A busy slot returns 503 and does not call either leg.

## Enforced budgets

Front intersection, compile-time constants:

| Limit | Value |
| --- | ---: |
| In-flight requests | 1 |
| Admission wait | 30 s, retried every 0.1 s |
| Admission lease | 660 s |
| Entitlement body | 64 MiB |
| Source body | 64 MiB |
| Filtered body | 64 MiB |
| Connect / send / read | 3 s / 5 s / 60 s |
| Read chunk | 64 KiB |

model-catalog, from source and `services/routing/model-catalog/config.yaml`. Durations below are code defaults. The example config sets only `http_concurrency: 8`. It does not set `overall_deadline` or `channel_timeout`. Private production config was not read, so a deployed override of those two durations is not claimed.

| Limit | Value |
| --- | ---: |
| Published catalog entries | 24, plus pinned standard list and table |
| Disk payload budget | 100,000,000 bytes |
| Authority memory cache | 32 MiB |
| Native manifest / API call | 64 MiB each |
| Management read | 8 MiB |
| AISIX inventory read | 16 MiB |
| HTTP concurrency | 8 |
| Channel timeout default | 8 s |
| Overall deadline default | 25 s |
| Pool timeout at those defaults | 30 s |
| Membership script | 256 KiB, 16 MiB memory, 2 s wall, 32 MiB worker heap |
| Response stream chunk | 64 KiB |

## Local stage sample

One run inside `apache/apisix:3.20.0-debian` with network disabled. Bodies were already in memory. `os.clock` is CPU time, not a network transfer. Entitlement and source rows are the time to hand back that local body. Filter time includes decode, intersection, and ETag. Every entitlement id was present in the source, so the response size matched the source.

| Case | Source bytes | Admission | Entitlement | Source | Filter and response | Status |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 486 rows | 23,840 | 0.009 ms | 0.002 ms | 0.002 ms | 3.093 ms | 200 |
| 4,000 rows | 196,026 | 0.006 ms | 0.002 ms | 0.001 ms | 22.302 ms | 200 |
| Slot already held | — | 0.003 ms | not called | not called | not called | 503 |

The near-zero transfer times do not describe the live network. They show that, once both bodies are local, filtering and response assembly are the measured work. No front cache was added.
