## ADDED Requirements

### Requirement: Measured weekly subscription capacity

Weekly capacity consumers SHALL use an active explicit tier override first, then a positive current-rule calibration supported by at least two windows, then the plan default. Both capacity-weighted strategies SHALL use this value for the ordinary weekly window. Purchased balances and reset credits MUST NOT increase subscription capacity.

#### Scenario: An override expires

- **GIVEN** an account with a measured weekly capacity of 9,000 credits from two current-rule windows
- **WHEN** its explicit override expires
- **THEN** its effective weekly routing capacity SHALL become 9,000 credits without changing the stored override
