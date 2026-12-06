## MODIFIED Requirements

### Requirement: Warmup sends minimal upstream responses request
For each submitted account, the system SHALL send a minimal upstream Responses API request intended to warm transport/session/model path behavior. The model used SHALL be the configured warmup model unless the authenticated API key has `enforcedModel`, in which case that enforced model is used instead (consistent with normal request enforcement). `warmup_model` SHALL NOT be sent as an upstream field. When the effective warmup model alias or key requires Ultrafast, every submitted account MUST satisfy Ultrafast subscription eligibility and the upstream routing hint MUST carry the canonical model and tier. The warmup request SHALL remain small and deterministic. Submissions SHALL run in parallel with a maximum concurrency of 5 accounts per warmup execution.

#### Scenario: Warmup request uses enforced model precedence when present
- **WHEN** an authenticated API key has `enforcedModel` configured
- **THEN** warmup upstream requests use `enforcedModel` for model selection and do not include a `warmup_model` upstream field

#### Scenario: Warmup fan-out is concurrency bounded
- **WHEN** a warmup execution submits requests for more than five accounts
- **THEN** the service runs warmup submissions in parallel while ensuring no more than five account submissions are in flight at once
