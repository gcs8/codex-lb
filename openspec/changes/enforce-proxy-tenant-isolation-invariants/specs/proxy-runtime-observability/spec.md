## ADDED Requirements

### Requirement: Stream delta relay eligibility

Only positively identified non-terminal delta frames SHALL qualify for verbatim relay. The proxy SHALL parse lifecycle, usage-bearing and unrecognized frames for normal settlement.

#### Scenario: A terminal response includes usage

- **WHEN** a terminal response includes usage
- **THEN** the proxy settles the recorded input and output counts.
