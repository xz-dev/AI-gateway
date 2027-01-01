## Purpose

Deliver the authorized versioned model catalog to Pi without redundant transfers or unnecessary startup waits. Preserve the distinction between a cached local list and successful online validation.

## ADDED Requirements

### Requirement: Ordinary listing uses a compatible local snapshot first
The client SHALL make a compatible validated model list available without waiting for network completion on normal startup or ordinary `pi --list-models`. A local list SHALL NOT establish current authorization or gateway health.

#### Scenario: Warm listing with a stalled gateway
- **WHEN** the current provider has a compatible snapshot and remote validation has not returned
- **THEN** the ordinary listing can finish with that snapshot before the remote operation finishes
- **AND** offline initialization sends no catalog request

#### Scenario: Scope changes
- **WHEN** a different endpoint, credential, account, wire `client_version` or incompatible local metadata configuration is selected
- **THEN** the client does not present another scope's list or send its validator
- **AND** a missing or unverifiable binding requires a fresh compatible result

#### Scenario: Compatible Pi builds
- **WHEN** only the numeric xz build and commit suffix of the same Pi release change
- **THEN** the request and the snapshot use the same release version and the eligible snapshot remains usable

#### Scenario: Cold load fails
- **WHEN** a network-enabled load has no usable snapshot and the gateway fails
- **THEN** the client reports the failure instead of publishing an empty successful catalog

### Requirement: Forced refresh validates online within a bounded budget
A network-enabled `pi --list-models --refresh` SHALL request validation even with a fresh local snapshot. With a usable snapshot, the extension SHALL finish or report failure within its warm refresh budget or the caller deadline, whichever comes first. It SHALL NOT extend that budget with independent retries.

#### Scenario: Unchanged catalog
- **WHEN** a compatible snapshot and ETag exist and the gateway confirms no change
- **THEN** the client sends the original validator in `If-None-Match` and accepts an empty 304 as success
- **AND** it retains the same models, updates the successful check time and skips body parsing and metadata compilation

#### Scenario: Changed projection or missing validator
- **WHEN** the client lacks a usable validator or needs to rebuild for changed local metadata
- **THEN** it requests the full representation, not a conditional response that it cannot use
- **AND** a 304 without compatible local data cannot be reported as a successful refresh

#### Scenario: Transient failure with warm data
- **WHEN** a timeout, reset, truncated body, invalid JSON or failed enrichment prevents publication
- **THEN** the extension preserves the eligible last successful models and their validator and check time
- **AND** the user can distinguish cached output from a successful refresh and the CLI retains its failure status

#### Scenario: Credential denial or logout
- **WHEN** access is denied, including an authorization failure obscured by the public error policy, or the user logs out
- **THEN** the client does not use the rejected scope's cached result or validator as fallback and respects the public error policy

### Requirement: Successful catalog publication is atomic
Only a complete, validated and successfully enriched 200 response SHALL replace the saved projection. The published models, scope, validator and validation time SHALL correspond to the same successful result.

#### Scenario: New response omits ETag
- **WHEN** the gateway sends a complete changed catalog without an ETag
- **THEN** the client publishes the new models and clears the old validator

#### Scenario: Concurrent and superseded refreshes
- **WHEN** equivalent requests overlap within one scope or a previous scope completes after a switch
- **THEN** equivalent refreshes share work and a cancelled or superseded result cannot overwrite the active projection

### Requirement: Gateway reuse depends on current access and current catalog contents
For `GET /v1/models` with nonempty `client_version`, the gateway SHALL validate the caller's current entitlements and the current source representation before using any saved intersection or returning 304. It SHALL preserve authorized membership, catalog order and existing failure behavior. It SHALL bound storage by count and bytes.

#### Scenario: Repeated authorized request
- **WHEN** the same authorized view and source bytes remain valid and a filtered result is cached
- **THEN** the gateway can reuse the final result without transferring and filtering the full internal catalog again
- **AND** a matching client validator yields 304 without a body while an unconditional request gets the same authorized representation

#### Scenario: Access changes before catalog contents change
- **WHEN** a caller loses access to a model or presents a validator from a different entitlement set
- **THEN** only the current authorized result participates in the conditional check and no forbidden data is served
- **AND** a failed authorization check prevents reuse even with a matching old validator

#### Scenario: Source changes within or across generations
- **WHEN** enrichment republishes changed bytes in the same generation, a newer generation changes membership, or a different version is requested
- **THEN** the old projection cannot establish a cache hit for the new representation
- **AND** a late old build cannot supersede the current result

#### Scenario: Authority unavailable or cache saturated
- **WHEN** the authoritative source cannot establish an eligible current representation
- **THEN** cached data cannot conceal the source failure
- **AND** when only the optimization cache is full, evicted or unavailable, ordinary authorized delivery still works within existing limits

### Requirement: HTTP content negotiation preserves representation semantics
The versioned catalog SHALL support transparent Brotli and gzip for eligible JSON bodies and identity for clients that require it. The gateway SHALL keep responses private, preserve `Vary` selectors including `Authorization` and `Accept-Encoding`, and apply conditional requests to the final representation.

#### Scenario: Negotiated delivery and explicit refusal
- **WHEN** clients explicitly accept Brotli or gzip, require identity or refuse an encoding at quality zero
- **THEN** each eligible encoded response decodes to exactly the identity JSON and no client receives a refused or double-applied encoding
- **AND** different encoded bytes never share the same strong validator

#### Scenario: Conditional precedence
- **WHEN** `If-Match` fails and `If-None-Match` would otherwise match
- **THEN** the gateway returns 412 rather than 304
- **AND** a GET with a matching `If-None-Match` and no failing precondition returns an empty 304 with the applicable validator and variation metadata

#### Scenario: Versioned root alias
- **WHEN** `GET /models` carries a nonempty `client_version`
- **THEN** it negotiates Brotli, gzip, identity and validators but retains the ordered Sub2API result without a second catalog lookup

#### Scenario: Unrelated routes
- **WHEN** a client requests the plain model list, a diagnostic refresh or an inference stream
- **THEN** this optimization does not change that route's ordering, authorization, compression or refresh semantics

### Requirement: Catalog diagnostics distinguish cached data from live validation
`/provider-info` SHALL distinguish last successful validation, current cached state, latest refresh attempt and any separate connection test. It SHALL report count, age, validator availability, status, encoding, transferred and decoded body sizes and stage timings where observable.

#### Scenario: Successful conditional hit
- **WHEN** the last validation returned 304
- **THEN** diagnostics show zero response body bytes and skipped compilation, not a fresh full download or zero network latency

#### Scenario: Stalled or failed refresh
- **WHEN** the last attempt failed and a previous projection remains eligible
- **THEN** diagnostics identify the fallback and the last known stage, separating time to headers, body read, compilation and total duration where available
- **AND** unavailable values are unknown, not zero, and no raw validator, key, proxy credential, header set or payload is displayed
