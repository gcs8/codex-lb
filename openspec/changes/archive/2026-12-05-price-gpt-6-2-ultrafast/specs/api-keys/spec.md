## ADDED Requirements

### Requirement: GPT-6.2 Ultrafast fallback pricing

When the effective response tier is Ultrafast and the bundled fallback applies, request costs and API-key settlement MUST use the GPT-6.2 rates in the following table. The table lists the promotion through February 28, 2027 (Pacific time), in USD per million tokens in input / cached input / output order.

| Model | Up to 272,000 input tokens | Above 272,000 input tokens |
| --- | --- | --- |
| `gpt-6.2-astra` | 24 / 1.20 / 120 | 48 / 2.40 / 180 |
| `gpt-6.2-sol` | 6 / 0.30 / 30 | 12 / 0.60 / 45 |

#### Scenario: Offline Sol settlement at the context boundary

- **GIVEN** bundled pricing and a confirmed GPT-6.2 Sol Ultrafast response
- **WHEN** usage is 272,000 input tokens, including 100,000 cached, and 100,000 output tokens
- **THEN** the API-key limit settles at 4,062,000 microdollars
- **AND** one additional uncached input token changes the settlement to 6,624,012 microdollars
