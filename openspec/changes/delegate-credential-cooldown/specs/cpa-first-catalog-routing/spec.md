## MODIFIED Requirements

### Requirement: AISIX resolves backend priority with one `*` fallback to CPA

Every model ID SHALL first resolve in AISIX by its native order: an exact logical route or direct model, then the most specific single-`*` glob row, then one direct model named `*` that targets the CPA pool with `model_name: "*"`. A `*` match SHALL forward the requested ID to CPA unchanged. The gateway SHALL NOT consult a catalog, routing index, membership snapshot or naming rule. AISIX resources SHALL contain exactly one `*` row with that shape and explicit `cooldown: {enabled: false}`, no routing target SHALL name `*`, and `*` SHALL NOT appear in AISIX `/v1/models` or catalog membership. Adding a backend SHALL mean adding AISIX rows, with no entrance change.

#### Scenario: AISIX-defined ID wins
- **WHEN** a request names `claude-opus-5-5` (logical route) or `codex/gpt-6-luna` (direct row)
- **THEN** AISIX serves it through that exact row, not `*`

#### Scenario: More specific glob wins
- **WHEN** AISIX defines `devin/*` and a request names `devin/swe-2`
- **THEN** the `devin/*` row serves it, not `*`

#### Scenario: CPA-only ID reaches CPA unchanged
- **WHEN** AISIX receives an ID it does not define, bare or containing `/`
- **THEN** AISIX forwards it through `*` to CPA with the same ID and its configured CPA credential

#### Scenario: Unknown everywhere
- **WHEN** neither AISIX nor CPA knows the ID
- **THEN** the client receives CPA's model-not-found cause wrapped by AISIX as a 400 `upstream_error`, with no retry against another backend

#### Scenario: Fallback row cannot silently disappear
- **WHEN** resources lack the `*` row, contain two, enable cooldown, give it another `model_name` or provider key, or route a target to `*`
- **THEN** local validation and the Ansible AISIX deploy fail before activation

#### Scenario: Wildcard stays out of the catalog
- **WHEN** model-catalog reads AISIX `/v1/models`
- **THEN** the list contains no `*` row and catalog bodies are unchanged by the fallback
