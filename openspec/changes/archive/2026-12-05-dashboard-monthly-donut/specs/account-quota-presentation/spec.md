## ADDED Requirements

### Requirement: Dashboard monthly quota donut

The dashboard overview SHALL expose `summary.monthlyWindow` for accounts with an effective monthly observation and return null when none report one. It SHALL include the reporting account count, window duration, earliest reported reset, and remaining percentage. When every reporting account has a known capacity, totals SHALL sum their remaining and capacity credits and the percentage SHALL be capacity-weighted. Otherwise the overview SHALL use the mean reported remaining percentage and leave both credit totals null.

#### Scenario: Monthly quota is present

- **WHEN** one or more accounts report a monthly window such as 43,200 minutes
- **THEN** the dashboard shows a monthly donut with the used percentage, earliest reset when known, and only the reporting accounts in its legend
- **AND** a monthly-only pool shows just the monthly donut, while weekly and 5h donuts are included when their windows are present

#### Scenario: Monthly quota is absent

- **WHEN** no in-scope account reports a current monthly window, including after a paid plan supersedes a historical monthly sample
- **THEN** the dashboard omits the monthly donut and retains its existing 5h and weekly layout
