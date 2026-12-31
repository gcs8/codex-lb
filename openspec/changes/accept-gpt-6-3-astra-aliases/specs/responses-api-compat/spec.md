## MODIFIED Requirements

### Requirement: Responses routes preserve the Ultrafast service tier

Subscription Responses (HTTP and WebSocket), Chat Completions and compact routes MUST accept the canonical `ultrafast` service tier from the body, a supported model's `-ultrafast` alias, or API-key enforcement. Supported alias bases MUST include `gpt-6-astra`, `gpt-6.1-sol`, `gpt-6.2-sol`, `gpt-6.2-astra` and `gpt-6.3-astra`. The upstream payload MUST contain the canonical model and tier, with a subscription routing hint of `model=<canonical model>;tier=ultrafast`. Fast Mode prohibition MUST preserve Ultrafast. When upstream reports the actual response tier, request logging MUST preserve `ultrafast` using the existing requested, actual, and billable tier contract.

#### Scenario: Explicit Ultrafast request is forwarded

- **WHEN** a client sends a Responses request with `service_tier: "ultrafast"`
- **THEN** the forwarded upstream payload contains `service_tier: "ultrafast"`

#### Scenario: Upstream confirms Ultrafast processing

- **WHEN** upstream completes a request with `response.service_tier: "ultrafast"`
- **THEN** the actual and billable request-log tiers are `ultrafast`

#### Scenario: GPT-6.3 Astra Fast alias is forwarded as the canonical model

- **WHEN** a client sends a Responses request for `gpt-6.3-astra-fast` without a service tier
- **THEN** the forwarded upstream payload contains model `gpt-6.3-astra` and `service_tier: "priority"`
