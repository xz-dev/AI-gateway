# Pi model-list baseline — 2026-12-25

One local sample of the installed Pi `1.10.0-xz.520.1.ga499f530`. The companion extension was its clean `main` checkout `004e1070834a7019e80f6f219831fd8f0b245141`, loaded with `--no-extensions -e`. The default set is that Pi's normal extension discovery. No catalog body, key, or request payload was saved.

`first` is the first byte on stdout. Pi prints the table at the end, so this is not a streaming catalog byte. `startup` is a separate `--version` run in the same mode. It is not subtracted from the list time: with no extensions, `--version` took longer than `--list-models`. The external kill deadline was 90 seconds for refresh and was not reached. `exit 1` below is Pi's own result.

| Mode | Command | First | Total | Exit | Rows |
| --- | --- | ---: | ---: | ---: | --- |
| none | `--version` | 0.560 s | 0.570 s | 0 | — |
| none | `--list-models` | 0.282 s | 0.294 s | 0 | openai-codex 11 |
| none | `--list-models --refresh` | 1.278 s | 1.286 s | 0 | openai-codex 11 |
| companion | `--version` | 0.110 s | 0.119 s | 0 | — |
| companion | `--list-models` | 0.532 s | 0.546 s | 0 | openai-api-extension 486, openai-codex 11 |
| companion | `--list-models --refresh` | 55.297 s | 55.312 s | 1 | same 486 + 11; stderr text not kept |
| default | `--version` | 0.113 s | 0.123 s | 0 | — |
| default | `--list-models` | 27.734 s | 27.759 s | 0 | 486 extension, openai-codex 11, opencode 9, opencode-go 34 |
| default | `--list-models --refresh` | 61.229 s | 61.275 s | 1 | same 540; stderr text not kept |

A second refresh sample, stdout discarded:

- Companion: 61.385 s, exit 1. Stderr: `Error: Model catalog refresh timed out; showing cached models.`
- Default: 40.523 s, exit 1. Stderr: one existing extension-package warning, then `ECONNRESET` from the companion extension, then the cached-model fallback. This is not the same failure as the 61.275 s sample.

The no-extension runs still wrote 7 stderr lines. They warn that configured model patterns name `openai-api-extension/...` models, which that process did not load. They are settings warnings, not catalog rows.

These are single runs. They do not identify the slow hop, the encoding, or compilation time.
