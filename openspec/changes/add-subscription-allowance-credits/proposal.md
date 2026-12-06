## Why

API-equivalent cost includes API tier prices and long-context surcharges. Operators also need a subscription allowance estimate for calibration.

## What Changes

Persist versioned subscription credits on requests and all five usage rollups. Display credits alongside API-equivalent USD in Dashboard, Reports and usage APIs.

## Impact

One additive migration reconstructs credits from retained requests. Reset and purchased reserves on Weekly Pace and Pool Burn are follow-up work in #10.
