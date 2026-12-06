# Monthly observations

The quota duration is independent of the plan's estimated credit capacity. Team accounts have reported lone primary windows of both 43200 and 43800 minutes. The inclusive 28–32-day band recognizes both without confusing ordinary 300-minute or 10080-minute windows. An explicit zero-duration secondary is a placeholder; an unknown secondary duration is preserved.

For example, a Team window with 43800 minutes and 96 percent used is Monthly 4 percent remaining. Its monthly credit estimates remain null when no capacity is known. Newer ordinary short or weekly samples supersede older monthly history for plans without monthly capacity, preserving paid-plan upgrades. Existing history is retained; subsequent ordinary refreshes normalize new samples.

See [the requirements](spec.md) and [the #1367 change](../../changes/archive/2026-09-10-fix-observed-monthly-quota/context.md) for reproduction and verification evidence.

The dashboard monthly donut uses those same effective account observations. A Free account with 80% remaining has about 907 of 1,134 credits. If a Team account with 4% remaining joins that pool and its allowance is unknown, the donut switches to a percentage scale. Its center then shows the average of the two reported percentages (42%). The earliest reset identifies the next account due to refresh its allowance.

## Additional quota observations

A reserve observed July 1 at noon with zero usage and a July 8 noon reset is on standby. Allow five minutes of polling or clock skew when identifying a rolling reset. Zero usage with a fixed reset well inside the window can still describe an active window. Preserve the last reserve observation across omissions so the panel can show its date and resume reporting if the offer returns.
