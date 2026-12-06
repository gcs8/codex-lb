## Why

Offline startup falls back to Standard pricing for GPT-6.2 Astra and Sol when the response reports Ultrafast. This understates logged costs and API-key spending.

## What Changes

Supply the published short- and long-context Ultrafast prices in the existing fallback entries. Use the existing catalog precedence, response-tier selection and decimal settlement path.

## Capabilities

- `api-keys` gains bundled GPT-6.2 Ultrafast prices.

## Impact

The change affects API-equivalent cost estimates and monetary limits. It requires no configuration or migration.
