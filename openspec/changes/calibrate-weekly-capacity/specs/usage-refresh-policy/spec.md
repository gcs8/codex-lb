## MODIFIED Requirements

### Requirement: Usage capacity recognizes upstream ChatGPT plan types

The system MUST recognize account plan types returned by upstream ChatGPT auth and usage payloads when calculating absolute usage capacity. The plan fallback for weekly (secondary) capacity MUST be derived from the published monthly subscription quota as `7560 x tier multiplier x 7 / 30`, with default multipliers of 1 for Plus, Business, Team and Edu, 10 for Pro Lite and Enterprise, 20 for Pro and 50 for Pro Max. Pro plans MUST contribute zero estimated five-hour capacity. In the absence of a reported short window, routing MUST evaluate their long-window usage and the dashboard MUST omit their five-hour window.

#### Scenario: Weekly-only Pro Max with an override

- **GIVEN** a `promax` account with only a weekly window and an active 12× override
- **WHEN** the proxy builds its pooled capacity
- **THEN** it contributes 21,168 weekly credits and zero five-hour credits

#### Scenario: Weekly capacity is the monthly quota pro-rated to seven days

- **GIVEN** an account whose stored `plan_type` is `pro` without an eligible measurement or active override
- **WHEN** the system resolves its secondary capacity
- **THEN** the capacity is `35280.0` (`7560 x 20 x 7 / 30`)
- **AND** the weekly credits pace reports the pool's monthly-quota equivalent as the weekly total `x 30 / 7`

### Requirement: Per-account subscription tier override

The system MUST let an operator with account write permission set an optional per-account tier override with an optional end time, through `PUT /api/accounts/{account_id}/quota-tier`, either as a multiplier of the Plus monthly quota (between 0.1 and 100) or as a raw monthly credit allowance (between 1 and 7,560,000), which is treated as `credits / 7560` x Plus. Setting both in one request MUST be rejected with HTTP 400. While the override is active the account's weekly capacity MUST be `7560 x override x 7 / 30` and its 5 h capacity MUST scale by `override / plan multiplier`. After the end time, or when the override is cleared with `null`, weekly capacity MUST use an eligible current-rule measurement if available, otherwise the plan default. An override MUST NOT create a primary or monthly capacity for a plan without one. The dashboard MUST interpret a picked end date as inclusive, ending at 00:00 of the following day in `America/Los_Angeles` (OpenAI's day boundary), and MUST show the resulting UTC instant before saving. Account summaries MUST report the override, its end time, the plan multiplier, the effective multiplier and the effective monthly credits.

#### Scenario: Owner-set Pro 200 tier until a date

- **GIVEN** an account whose stored `plan_type` is `pro`
- **WHEN** an operator sets its tier multiplier to `12` through 2026-10-29 Pacific, i.e. ending `2026-10-30T07:00:00Z`
- **THEN** before that time the account contributes `21168.0` weekly capacity
- **AND** from that time, without an eligible calibration, it contributes the plan's `35280.0`

#### Scenario: Override end time must be in the future

- **WHEN** an operator sets a tier override whose end time has already passed
- **THEN** the request is rejected with HTTP 400 and the account is unchanged

#### Scenario: Raw monthly credits are equivalent to their multiplier

- **GIVEN** an account whose stored `plan_type` is `prolite`
- **WHEN** an operator sets its monthly credit allowance to `45360`
- **THEN** its effective tier multiplier is `6.0`
- **AND** it contributes `10584.0` weekly capacity (`45360 x 7 / 30`)
