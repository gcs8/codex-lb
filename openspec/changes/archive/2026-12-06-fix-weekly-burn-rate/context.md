A six-hour sample with one 1% increase per hour burns 1% per hour even if the final 64 polls are flat. Each account contributes its observed increase divided by its own observation span, with the existing fleet minimum of 30 minutes to bound short bursts. Depletion reports this slope relative to the sustainable rate until reset. Weekly forecast and fleet runway sum the same slopes converted to credits per hour.

Rows on opposite sides of a known reset or duration change contribute no transition delta. A drop starts the next baseline. Earlier valid increases still describe demand within the six-hour window. Fewer than two distinct observation times provide no measurement.

The depletion-service regression contracts now check these quantities directly:

- Dense history, with and without a reset: six hourly one-point steps with a flat final 64 polls produce 1%/hour. The reset drop is excluded. The burn ratio and exhaustion timestamp follow from the measured rate.
- Bursts at one, three and eight samples per second: the same one-point movement over one hour produces 1%/hour at each density.
- Seed residual: a reset with a higher counter is also excluded. The measured movement is three points over three hours.
- Saturation: when the only step ages out, observed rate and burn are exactly zero, risk remains one and the ETA is absent.
- Short histories and cache corrections: a one-minute slice uses the 1,800-second denominator. Moving a monotone interior point rebuilds the cache but preserves total usage. Appends, evictions and reset-deadline corrections still invalidate cached data.
- Flat, non-saturated history: both rate fields are exactly zero and the existing risk classification follows current usage. A week-to-date account warning is evaluated separately from the measured burn.

Fleet exhaustion retains its own ETA. An individual warning also considers observed week-to-date usage against elapsed wall-clock quota time, matching the Pool burn projection tile even when working-day scheduling is configured.

The previous SQLite indexed-read change was already implemented on the integration branch and its OpenSpec delta was still open. Its query requirement is synced here so archiving it later preserves the six-hour read and its existing index-plan scenarios.
