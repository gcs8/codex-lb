## ADDED Requirements

### Requirement: Probe and input image egress

Account probes and quota warmups MUST resolve the account route before dispatch. Direct dispatch MUST require a successful unbound route decision. External input images MUST be fetched locally only for direct egress, with at most eight image URLs per request and a validated image media type before inlining.

#### Scenario: Account uses a proxy route

- **WHEN** an account-bound probe or warmup runs
- **THEN** the request uses the selected route and route failures preclude direct dispatch
