## Why

The proxy turns `<model>-fast` and similar suffixes into the real model plus request fields, but only for the models on its list. `gpt-6.3-astra` is missing, so `gpt-6.3-astra-fast` goes upstream unchanged and is rejected.

## What Changes

- Add `gpt-6.3-astra` to the supported alias bases.

## Capabilities

### Modified Capabilities

- `responses-api-compat`: `gpt-6.3-astra` aliases resolve like the other GPT-6 models.

## Impact

One entry in `app/modules/proxy/request_policy.py`. Requests for `gpt-6.3-astra` itself do not change.
