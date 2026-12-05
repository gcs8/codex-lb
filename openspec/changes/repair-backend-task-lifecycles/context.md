## Session and recovery boundaries

A usage poll may finish after the dashboard request that started it has disconnected. Its writes use background sessions. A successful poll with no additional limits establishes freshness for the current process until the regular poll interval elapses.

Automation claims keep their total compact budget across account retries. The claim timestamp fences completion when another worker has taken over. For example, if a manual run expires after its account was deleted, the scheduler records the failed claim without dispatching a probe.

Limit warmups expire pending attempts after one hour. An attempt's timestamp and row ID identify its completion even on databases that reuse deleted row IDs. Quota planner warmups with a recorded successful probe reconcile before evaluating whether another probe is allowed.

## Archive capacity

A full queue drops the incoming record when the producer runs on an event loop. Producers running off the event loop can wait for the writer. Operators should account for possible gaps during sustained saturation.
