## ADDED Requirements

### Requirement: Subscription allowance accounting

Each subscription request with known token counts and base rates SHALL accrue allowance credits at standard base USD divided by 0.04, multiplied by 1 for standard, 0.5 for flex, 2.5 for fast or priority, and 8 for ultrafast. Starting at 2026-10-11T00:00:00Z, gpt-6.1-sol SHALL use standard short-context base rates at every context length. The request log SHALL store null for unavailable estimates. Usage, demand, account, API-key and report folds SHALL sum available credits within their existing scopes. Historical backfill SHALL use retained request data and preserve existing USD totals.

#### Scenario: Priority subscription request crosses the long-context threshold

- **WHEN** a gpt-6.1-sol priority request after the cutoff has 300,000 uncached input tokens and no output
- **THEN** its allowance estimate is 37.5 credits and its API-equivalent cost is 2.40 USD

#### Scenario: Reports scoped by key

- **WHEN** a user views a report filtered to one authorized API key
- **THEN** summary, daily and distribution rows include allowanceCredits summed for that same key
