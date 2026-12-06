## ADDED Requirements

### Requirement: Dashboard credit reserves

The dashboard overview SHALL report available reset credits, their earliest known expiry, the sum of positive finite purchased balances, the number of accounts holding purchased credits, and the presence of unlimited purchased credit. The aggregate SHALL use the same account snapshots as Accounts and exclude paused and deactivated accounts. Unlimited accounts SHALL count as holders and contribute no numeric balance. An unquantified purchased-credit entitlement SHALL count as a holder without contributing a balance.

#### Scenario: Reserves accompany subscription projections

- **WHEN** eligible accounts hold six available reset credits with different expiries and 62,500 purchased credits
- **THEN** Weekly credits pace and Pool burn projection SHALL each label both reserves and show the earliest available expiry using the dashboard date preference
- **AND** changing reserves alone SHALL preserve subscription capacity, remaining credits, burn ratio and rate, shortfall, verdict and depletion ETA, including when a purchased balance allows routing past a subscription quota block
- **AND** reading the dashboard SHALL NOT redeem a credit

#### Scenario: Empty or unlimited reserves

- **WHEN** both reserve balances are zero and no account has unlimited credit
- **THEN** both cards SHALL omit the reserves section
- **WHEN** an eligible account reports unlimited purchased credit
- **THEN** both cards SHALL identify unlimited purchased credit and show any finite balance held by other accounts
