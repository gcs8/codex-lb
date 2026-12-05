## ADDED Requirements

### Requirement: Prepared HTTP streams retain cleanup ownership

The proxy MUST close the prepared upstream iterator, cancel and await any outstanding startup read, release the account stream lease and settle the API-key reservation through its existing owner when a Responses, Chat Completions, Images generation or Images edit stream exits before body iteration.

#### Scenario: Cleanup before handoff

- **WHEN** a prepared streaming response exits during the initial downstream write
- **THEN** cleanup completes before response teardown returns, even under cancellation, and the account slot is available again
