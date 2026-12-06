## ADDED Requirements

### Requirement: Soft reset preference for capacity-weighted routing

With earlier-reset preference enabled, an ordinary capacity-weighted draw SHALL weight each otherwise eligible account by its remaining effective long-window credits, its selection multiplier and the inverse time to the selected reset. The urgency factor SHALL be one day divided by the remaining long-window time or one hour divided by the remaining short-window time, capped at one. Candidates in later reset buckets SHALL remain eligible. When both reset times are unknown, the selector SHALL use the nominal duration of the preferred window.

An account with observed zero weekly usage and a weekly reset within one hour of a full week from now SHALL receive the same urgency as an account at the long-window floor. When at least one candidate in the effective pool has positive effective weight, capacity selection SHALL exclude zero-weight candidates before planner-cost narrowing, including for seeded sticky selection and deterministic probes. When every eligible candidate has zero effective weight, capacity selection SHALL fall back to deterministic least-used (or seeded least-used) selection so active accounts remain routable. A seeded pick SHALL stay stable across changes in positive weight magnitudes.

#### Scenario: New conversations span reset days

- **GIVEN** equally healthy accounts with equal remaining credits, selection multipliers and planner costs
- **AND** their running weekly windows reset in one day and four days
- **WHEN** capacity-weighted routing draws with earlier-reset preference enabled
- **THEN** their relative draw weights are four to one

#### Scenario: A rolling weekly reset can start naturally

- **GIVEN** an account with zero observed weekly usage and a reset seven days from now
- **WHEN** it competes with an otherwise equivalent account resetting today
- **THEN** their draw weights are equal for equal remaining credits

#### Scenario: Zero effective weight is excluded while a positive sibling exists

- **GIVEN** one candidate has exhausted its effective long-window capacity or has a zero draw multiplier and another candidate has positive effective weight
- **WHEN** capacity-weighted routing selects an account (unseeded, seeded, or deterministic probe)
- **THEN** selection picks the positive-weight candidate and does not readmit the zero-weight candidate

#### Scenario: All-zero effective pool falls back to least-used selection

- **GIVEN** every active candidate has zero effective long-window weight (for example, credit-backed or non-authoritative 100 percent local snapshots)
- **WHEN** capacity-weighted routing selects an account
- **THEN** selection still returns an active candidate via deterministic least-used (or seeded least-used) fallback rather than failing with `no_accounts`
