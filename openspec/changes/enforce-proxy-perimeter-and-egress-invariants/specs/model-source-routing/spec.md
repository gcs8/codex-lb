## ADDED Requirements

### Requirement: Model source forwarding destinations

Model source base URLs MUST be absolute HTTP(S) URLs with a valid authority and without userinfo, query or fragment. Model source POST requests MUST disable redirects.

#### Scenario: Previously saved destination does not pass validation

- **WHEN** a forwarding operation selects a saved source with an invalid base URL
- **THEN** the proxy MUST return a gateway error before sending a request

#### Scenario: Model source responds with a redirect

- **WHEN** a forwarding operation receives a redirect
- **THEN** no follow-up request is dispatched
