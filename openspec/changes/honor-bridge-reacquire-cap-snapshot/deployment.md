# Rollout and rollback results

The focused HTTP bridge patch was published in [PR #2561](https://github.com/Soju06/codex-lb/pull/2561). The source review reported no actionable comments. Application tests, PostgreSQL tests and migrations, lint, typing, OpenSpec, packaging and browser smoke passed. The required Docker build failed its dependency scan on the baseline. The PR remained draft at the time of rehearsal.

## Image rehearsal

The candidate used the deployed dependencies. A comparison of 5,860 application, configuration and environment files found one changed file, `app/modules/proxy/_service/http_bridge/request_submit.py`. Rehearsal containers used disposable data and stub upstreams with external networking disabled. The image checks covered:

- 215 idle-lease, cap matrix, balancer concurrency and public-route cases passed.
- All 196 HTTP bridge integration cases passed with the 120-second runner timeout.
- All eight targeted higher-cap and unlimited-cap cases failed on the original image as expected.
- The reader-handoff test took about 63 seconds on both images. With enough time for its 60-second watchdog, the broader bridge and proxy utility selection passed all 1,611 cases.

## Cutover outcome

The first attempt drained all blocking work. The candidate passed readiness and completed first and follow-up requests on both Responses routes. All four reservations settled. The acceptance check searched terminal logs by the client request ID, but the bridge records the upstream response ID. This caused an automatic rollback. A subsequent check found all four successful logs and confirmed upstream WebSocket transport.

Two later attempts aborted before stopping the service because requests remained in flight. Admission reopened after both attempts. The original image was healthy at handoff. Sustained acceptance of the candidate under load remains outstanding.

## Retry conditions

Before a retry, verify the running and candidate images, preserve the previous image and compose configuration, and take a consistent database backup. Arrange a maintenance window or wait for a fully drained service. Correlate smoke traffic by upstream response ID and key, verify settlement and transport on both routes, and observe representative load. An application rollback must preserve request and accounting writes.
