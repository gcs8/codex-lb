## ADDED Requirements

### Requirement: Captured peer for locality, identity and internal drain access

Request host resolution, internal drain access, dashboard proxy trust and trusted-header audit attribution MUST use the captured socket peer. The trusted-header sanitizer MUST remove both configured identity and group headers from untrusted peers.

#### Scenario: Peer outside configured trusted networks

- **WHEN** the captured socket peer is outside the configured trusted networks
- **THEN** the trusted-header sanitizer removes every occurrence of the identity and group headers

### Requirement: Public destinations for OIDC

OIDC configuration MUST reject non-global, reserved or multicast IP literals. Each server-side OIDC connection MUST use a validated destination with the original TLS identity and HTTP authority. DNS results MUST contain only public unicast addresses.

#### Scenario: Identity provider hostname resolution

- **WHEN** a provider hostname returns multiple addresses
- **THEN** the provider validates all addresses before dispatching a metadata or token request
