## ADDED Requirements

### Requirement: Recovery baseline selection uses persisted block timestamp precision

For persisted reset evidence, the scheduler MUST consider a matching baseline in any slot only if its UTC epoch second is strictly greater than the persisted `blocked_at`. It MUST use the same eligible baselines to determine whether exactly one quota slot matches the persisted reset deadline.

#### Scenario: A block-second sample precedes an eligible baseline
- **GIVEN** a slot has a matching sample in the block second and another matching sample at the start of the next second
- **WHEN** a qualifying adjacent reset transition follows the later baseline in that same second
- **THEN** the scheduler MUST use the later baseline for guarded recovery

#### Scenario: A sibling slot has a match only in the block second
- **GIVEN** one slot has an eligible matching baseline and a qualifying reset transition
- **AND** another slot has a matching sample only within the block second
- **WHEN** the scheduler resolves persisted recovery evidence
- **THEN** the first slot MUST remain the unique match

#### Scenario: A sibling has a matching baseline in the next second
- **GIVEN** two slots have eligible matching baselines and only one has reset
- **WHEN** the scheduler resolves persisted recovery evidence
- **THEN** it MUST preserve the cooldown and its block markers

#### Scenario: All matching samples fall within the block second
- **WHEN** every matching sample was recorded in the block second and a later sample reports available usage
- **THEN** the scheduler MUST preserve the cooldown and its block markers
