# Runtime limits and private artifacts

The worker retains up to 10,000 firewall decisions, 4,096 entries per dashboard user index, 4,096 external identity results, 256 account selections and 64 SQLite bulk history queries. Cache misses still read the authoritative source. A user write invalidates both user indexes and the derived local authentication state, including fills that started before the write.

A worker admits up to 128 asynchronous audit submissions. At capacity it logs a warning and declines the new submission. Awaited audit writes remain available. For example, an awaited entry with no explicit request ID uses the active request ID.

Master-key initialization writes a complete private file beside the destination and publishes it with a hard link. Concurrent initializers read the published key. When the filesystem rejects hard links, the initializer creates the destination exclusively with owner-only permissions. Existing keys continue to load directly.

Response dumps preserve the original payload fingerprint for deduplication. The stored JSON masks credential fields, including those within nested header maps. A payload that cannot be parsed is omitted. Both the compressed payload and its metadata are private from creation.

The metrics listener uses the application's existing host selection. Dashboard password management operations share an address budget of eight attempts per minute independent of sign-in attempts and return the retry interval on exhaustion.
