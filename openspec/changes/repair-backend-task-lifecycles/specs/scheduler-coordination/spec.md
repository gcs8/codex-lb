## ADDED Requirements

### Requirement: Background jobs own their sessions and claims

Detached database work MUST use independently owned sessions. A retried automation MUST use one compact budget across its attempts. Only the holder of the current claim may persist its terminal result. An expired warmup claim with a durable successful probe MUST be reconciled before evaluating new probe eligibility.

#### Scenario: An automation claim changes during a run

- **WHEN** the previous holder attempts to finish after another worker has reclaimed the run
- **THEN** the new claim and its outcome are preserved

#### Scenario: A refresh caller disconnects

- **WHEN** a caller closes its session during a shared refresh
- **THEN** the refresh may complete with its own database resources

#### Scenario: A manual claim expires after its assigned account becomes unavailable

- **GIVEN** the manual run has already been claimed and its reclaim window has elapsed
- **WHEN** the scheduler finds that its account has been deleted or is ineligible for dispatch
- **THEN** the current claim MUST finish as failed without an upstream request

#### Scenario: A limit warmup worker exits with an unfinished attempt

- **WHEN** a pending attempt is more than one hour old
- **THEN** the next refresh for that account MUST free the attempt for retry
- **AND** a completion from the expired attempt MUST leave its replacement untouched

#### Scenario: A scheduler cycle encounters a database error

- **WHEN** one due cycle fails during a database write
- **THEN** the scheduler MUST roll back its transaction before processing the next cycle
