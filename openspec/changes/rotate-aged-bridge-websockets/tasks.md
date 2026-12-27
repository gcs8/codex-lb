# Tasks

- [x] 1.1 Record the connect time on session creation and on every connection replacement.
- [x] 1.2 Retire idle sessions with a socket of 50 minutes or older; keep every session that still has work.
- [x] 1.3 At capacity, wait for pruned sessions to close before refusing a request.
- [x] 1.4 Release the reader slot before deferred retirement and track that retirement for shutdown.
- [x] 2.1 Cover both HTTP routes and the reconnect path in `tests/integration/test_http_responses_bridge.py`.
- [x] 2.2 Cover the guards, capacity, reader failure and shutdown in `tests/unit/test_http_bridge_socket_age.py`.
