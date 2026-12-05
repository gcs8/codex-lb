## Compatibility

A file pin records the registering API key and upstream account. Pins created before the migration have a null key and remain readable in the anonymous scope. Authenticated finalize and Responses requests require a live pin for every referenced file under the requesting key. Files registered before the migration require a fresh upload for authenticated use.

Existing authenticated sticky sessions acquire a fresh selection key.

Warmup requires an active proxy API key. Each submission uses that key’s model restrictions, admission checks and usage limits. Reported upstream usage settles against the key’s limits. Dashboard aggregates and API-key request-log summaries exclude warmup rows.

Upgraded bridge owners require an authentication envelope issued within the last 60 seconds, with up to five seconds of forward clock skew. An older origin forwarding to an upgraded owner receives a forwarding validation error until the origin is upgraded.

Realtime SDP and sideband connections cannot observe all model selections or terminal usage. Both endpoints return HTTP 403 for keys with a model allowlist, an enforced model or a usage limit.
