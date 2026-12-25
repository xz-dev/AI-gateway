## REMOVED Requirements

### Requirement: Rate-limit cooldown is isolated per target
**Reason**: A target represents a pool and cannot identify the credential that failed.
**Migration**: Disable AISIX direct-model cooldown, including the wildcard, and leave credential cooldown to CPA.

## ADDED Requirements

### Requirement: Failure history stays with the credential owner

AISIX SHALL require an explicit disabled cooldown on every direct model, including wildcard and glob rows. A failed request SHALL NOT exclude a model from later requests. The router MUST NOT infer a credential suspension from a pooled target failure.

#### Scenario: A pooled target returns 429 or 503
- **GIVEN** an ordered route with a healthy secondary
- **WHEN** the primary fails before output and supplies Retry-After
- **THEN** fallback may run within the existing budget and the next request tries the primary first
- **AND** the router does not replay committed output

#### Scenario: Policy drift
- **WHEN** a direct row lacks explicit boolean false or carries stale cooldown parameters
- **THEN** the resource policy gate rejects it before activation

### Requirement: Native first-output guard

The deployment SHALL use the existing Sub2API first-output guard for native streaming OpenAI Responses. It SHALL NOT change provider images, account retry policy or temporary account blocks to implement this guard.

#### Scenario: No semantic output
- **WHEN** an eligible request is still awaiting semantic output, including waiting for upstream headers
- **THEN** the configured limit is 300 seconds for ordinary effort and 360 seconds for high, xhigh or max
- **AND** the guard does not limit the duration of generation after output begins

#### Scenario: AISIX stream budget
- **WHEN** the deployment forwards a streaming request through AISIX
- **THEN** AISIX SHALL use `upstream.stream_timeout_ms: 360000` for upstream stream startup and idle gaps, not total generation time

## MODIFIED Requirements

### Requirement: Recovery returns traffic according to native priority and hashing

Session-aware routes SHALL retain AISIX's stateless per-request recovery policy. An eligible recovered preferred target SHALL participate in selection again, including for sessions that previously used a fallback. The gateway SHALL NOT retain a session-to-fallback binding after recovery. Existing pre-content retry limits and the prohibition on replaying generated stream output SHALL continue to apply.

#### Scenario: Preferred target recovers
- **GIVEN** a session normally selects target A and uses B while A is excluded
- **WHEN** A becomes eligible again and the unchanged native route ordering selects A
- **THEN** the session's next request selects A again
- **AND** no fallback-session lifetime must expire first

#### Scenario: Fallback remains bounded before generated content
- **WHEN** the selected target fails before generated content and another target is eligible
- **THEN** AISIX applies its existing within-tier and lower-tier fallback policy within configured budgets
- **AND** selection introduces neither cross-request cooldown nor additional retry layers

### Requirement: A gateway-selected missing target is a routing failure

For a valid public aggregate, AISIX SHALL treat a structured upstream rejection identifying the selected internal model or its provider as missing as a gateway routing failure, not a caller error. Before response commitment, a terminal missing-target failure SHALL return 502; if the router determines that no candidate is available, it SHALL return the existing 503 unavailable response. This classification SHALL NOT change retry budgets, route ordering, direct unknown-model errors, or policy error status and body.

#### Scenario: Primary fails and the selected backup model is missing
- **GIVEN** a valid aggregate whose primary returns 503
- **WHEN** the selected backup returns 400 with a structured `model_not_found` error for its internal target
- **THEN** the final response is 502 for the routing failure or 503 for aggregate unavailability, not 400

#### Scenario: Primary is cooling and the selected backup provider is missing
- **GIVEN** a legacy configuration excluded a primary after a transient failure and its backup provider no longer exists
- **WHEN** the replacement configuration is activated
- **THEN** the prior failure alone cannot exclude the primary or force selection of that backup

#### Scenario: Primary is unhealthy and the selected backup provider is missing
- **GIVEN** the primary fails an independent health check and is skipped
- **WHEN** the selected backup returns a structured 400 identifying its internal provider as unknown
- **THEN** the final response is 502 for the routing failure or 503 for aggregate unavailability, not 400

#### Scenario: No candidate is available
- **WHEN** the aggregate has no available candidate and uses its fail-fast policy
- **THEN** AISIX returns 503 with the existing `all_candidates_unavailable` code and preserves any applicable retry hint

#### Scenario: Client names an unknown public model
- **WHEN** a client requests a model that does not resolve to a public route
- **THEN** the client receives the original 400 or 404 rather than a gateway failure

#### Scenario: Selected target rejects the request under policy
- **WHEN** an aggregate target returns a policy rejection with status 400 or 403
- **THEN** the status and error envelope remain unchanged, including the fields used by Sub2API for policy classification
