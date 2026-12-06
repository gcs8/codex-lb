## ADDED Requirements

### Requirement: Account weekly capacity evidence

Accounts SHALL expose measured weekly credits, surviving window count, confidence, rule version, last calibration time and active weekly capacity source. Confidence SHALL be none for zero windows, low for one, medium for two or three, and high for four or more. The Accounts detail panel SHALL show the measurement and source. Only operators with accounts:write permission SHALL be able to request recalibration.

#### Scenario: A single measured window

- **WHEN** a reader inspects an account with one qualifying window and no active override
- **THEN** the detail panel SHALL show its low-confidence estimate and plan-default source
- **AND** the reader SHALL have no recalibration action
