## MODIFIED Requirements

### Requirement: API key service tier enforcement applies to upstream Responses requests

When an API key carries an enforced service tier, the proxy MUST override any
incoming Responses request service tier with that enforced value before route
selection. The omit-equivalent client values `auto` and `default` MUST count as
an omitted tier when tracking whether the enforced value supplied the request's
tier. The legacy alias `fast` MUST be treated as `priority`.

For a subscription-account route, when an authoritative account catalog says
the selected model never advertises the enforced tier and that tier is not `ultrafast`, the proxy MUST remove
that tier from the effective request before account selection and upstream
forwarding. The resulting effective tier MUST survive internal owner
forwarding unchanged. This fallback MUST NOT remove an explicit non-default
client tier, MUST NOT alter a request routed through an external model source,
and MUST NOT apply when the account catalog has no authoritative answer for the
model.

#### Scenario: Enforced service tier overrides the request payload

- **GIVEN** the selected account model advertises the `priority` service tier
- **WHEN** an API key is configured with `enforcedServiceTier: "priority"`
- **AND** an incoming Responses request asks for `service_tier: "default"`
- **THEN** the forwarded upstream payload uses `service_tier: "priority"`

#### Scenario: Omit-equivalent request permits account-catalog fallback

- **GIVEN** an account model authoritatively advertises no `priority` service tier
- **WHEN** an API key is configured with `enforcedServiceTier: "priority"`
- **AND** an incoming Responses request omits `service_tier` or supplies `auto` or `default`
- **THEN** the account-routed upstream payload omits `service_tier`
- **AND** an internal owner forward preserves that effective omission

#### Scenario: Explicit non-default tier is not downgraded

- **GIVEN** an account model authoritatively advertises no `priority` service tier
- **WHEN** a client explicitly requests `service_tier: "priority"` or the equivalent `fast` alias
- **THEN** API-key enforcement does not make the tier eligible for account-catalog fallback

#### Scenario: Fast alias is applied as priority

- **WHEN** an API key is configured with `enforcedServiceTier: "fast"`
- **THEN** the forwarded upstream payload uses the canonical value `priority`

### Requirement: Cursor GPT-5 model aliases normalize to canonical slugs

For Responses proxy traffic, the service MUST recognize Cursor-style GPT-5 model aliases formed by appending known suffix tokens
(`minimal`, `low`, `medium`, `high`, `xhigh`, `extra`, `fast`, `priority`, `ultrafast`, `reasoning`, `thinking`) to supported GPT family slugs, including the GPT-5.6
personality slugs `gpt-5.6-sol`, `gpt-5.6-terra`, and `gpt-5.6-luna`. The alias
resolver MUST match longer qualified canonical slugs before shorter family prefixes so aliases such as `gpt-5.4-mini-high` and `gpt-5.3-codex-fast` normalize
to the intended model. Unknown suffix tokens MUST leave the requested model unchanged; `ultra` and `max` are not suffix tokens (they are not effort levels
every GPT-5-family base supports — `gpt-5.6-luna` advertises no `ultra`), so
labels such as `gpt-5.6-sol-ultra` pass through unchanged.

#### Scenario: Qualified mini model alias normalizes reasoning

- **WHEN** a client sends a Responses request with `model: "gpt-5.4-mini-high"`
- **THEN** the forwarded upstream request uses `model: "gpt-5.4-mini"`
- **AND** the forwarded upstream request uses `reasoning.effort: "high"`

#### Scenario: Qualified codex model alias normalizes service tier

- **WHEN** a client sends a Responses request with `model: "gpt-5.3-codex-fast"`
- **THEN** the forwarded upstream request uses `model: "gpt-5.3-codex"`
- **AND** the forwarded upstream request uses `service_tier: "priority"`

#### Scenario: GPT-5.6 personality alias normalizes reasoning and service tier

- **WHEN** a client sends a Responses request with `model: "gpt-5.6-sol-extra-high-fast"`
- **THEN** the forwarded upstream request uses `model: "gpt-5.6-sol"`
- **AND** the forwarded upstream request uses `reasoning.effort: "high"`
- **AND** the forwarded upstream request uses `service_tier: "priority"`

#### Scenario: GPT-5.6 ultra-suffixed label is not rewritten

- **WHEN** a client sends a Responses request with `model: "gpt-5.6-sol-ultra"`
- **THEN** the forwarded upstream request keeps `model: "gpt-5.6-sol-ultra"` unchanged

### Requirement: Responses routes preserve the Ultrafast service tier

Subscription Responses (HTTP and WebSocket), Chat Completions and compact routes MUST accept the canonical `ultrafast` service tier from the body, a supported model's `-ultrafast` alias, or API-key enforcement. Supported alias bases MUST include `gpt-6-astra`, `gpt-6.1-sol`, `gpt-6.2-sol` and `gpt-6.2-astra`. The upstream payload MUST contain the canonical model and tier, with a subscription routing hint of `model=<canonical model>;tier=ultrafast`. Fast Mode prohibition MUST preserve Ultrafast. When upstream reports the actual response tier, request logging MUST preserve `ultrafast` using the existing requested, actual, and billable tier contract.

#### Scenario: Explicit Ultrafast request is forwarded

- **WHEN** a client sends a Responses request with `service_tier: "ultrafast"`
- **THEN** the forwarded upstream payload contains `service_tier: "ultrafast"`

#### Scenario: Upstream confirms Ultrafast processing

- **WHEN** upstream completes a request with `response.service_tier: "ultrafast"`
- **THEN** the actual and billable request-log tiers are `ultrafast`
