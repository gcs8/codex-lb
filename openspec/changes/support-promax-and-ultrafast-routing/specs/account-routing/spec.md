## ADDED Requirements

### Requirement: Pro Max and Ultrafast subscription eligibility

The proxy MUST preserve the stored `promax` plan and treat it as eligible for Pro-gated models. For Ultrafast it MUST select only a model-eligible Pro Max account until per-account discovery is authoritative. With authoritative discovery it MUST select only an account advertising Ultrafast for that model, including on connection reuse. A pool without an eligible subscription account MUST refuse the request before upstream dispatch.

#### Scenario: An undiscovered account joins an authoritative pool

- **GIVEN** one account advertises Ultrafast and another account with the same plan has no catalog
- **WHEN** an Ultrafast request is scoped to the undiscovered account
- **THEN** selection fails with `no_plan_support_for_model`

#### Scenario: Bootstrap without Pro Max

- **WHEN** an Ultrafast request arrives before discovery and only Plus, Pro Lite or Pro accounts are available
- **THEN** HTTP ingress returns 503 and does not dispatch the request
