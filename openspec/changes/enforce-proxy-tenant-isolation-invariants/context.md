## Compatibility

A file pin records the registering API key and upstream account. Existing rows have a null key and remain readable in the anonymous scope. A keyed client with a file registered before the migration can upload it again to establish ownership. Existing authenticated sticky sessions acquire a fresh selection key.

Upgraded bridge owners require an authentication envelope issued within the last 60 seconds, with up to five seconds of forward clock skew. An older origin forwarding to an upgraded owner receives a forwarding validation error until the origin is upgraded.

Realtime SDP and sideband connections cannot observe all model selections or terminal usage. Both endpoints return HTTP 403 for keys with a model allowlist, an enforced model or a usage limit. For example, a key with a daily token limit can use a metered Responses endpoint and receives a policy denial on Realtime.
