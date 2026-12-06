## Why

A single account in the earliest weekly reset bucket can receive every new conversation. A freshly reset account can stay idle indefinitely because its reported reset keeps moving until its first request.

## What Changes

- Weight capacity draws by remaining credits and bounded time to the preferred reset.
- Give an unused weekly window with a rolling full-week deadline its full capacity weight.
- Exclude zero-weight accounts from capacity selection, including sticky substitutes and deterministic probes.

## Impact

The existing dashboard preference controls the change. It affects capacity selection and requires no new configuration, storage or upstream requests.
