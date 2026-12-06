# Design

Use the latest samples for the accounts visible to the key. A newer monthly-only observation replaces older slots. A newer weekly observation replaces an older monthly window. Reuse the five-second sibling-fetch margin to keep windows reported together, and normalize a weekly primary into the secondary slot before expiration.

Take one clock reading for every aggregate window. The existing primary and monthly projection retains capacity, zeros elapsed usage and clears its reset. For weekly samples, an elapsed reset indicates an account may have stopped refreshing entirely. Exclude its capacity as well as its usage until another sample arrives. For example, with two Plus accounts, if one weekly reset has elapsed, only the live account's 1,764 weekly credits count.

All projections operate on request-local rows. The account-pool percentage, quota admission and dashboard statistics continue to use their existing calculations.
