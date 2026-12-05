## MODIFIED Requirements

### Requirement: Native WebSocket bursts retain bounded ordered delivery
The native WebSocket adapter MUST retain ordered delivery of at least 256 small frames while its consumer is temporarily unscheduled. Its decoded receive queue MUST be bounded by 4096 events. It MUST enforce a 32 MiB budget that counts UTF-8 text, binary data, the second payload representation for interpreted Responses frames and event metadata. An empty queue MUST accept an interpreted Responses frame when both text representations fit within 32 MiB and only its metadata takes the total over budget. The queue MUST charge the full size of the admitted frame, including metadata. It MUST continue processing send acknowledgements without waiting for the data consumer. A genuinely overflowing connection MUST fail locally without blocking unrelated connections or penalizing account health. This change MUST preserve the existing HTTP event-queue single-event allowance.

#### Scenario: Small-frame burst
- **WHEN** 256 small frames arrive before the consumer next runs
- **THEN** all frames remain available in order without a transport failure

#### Scenario: Send acknowledgement during a burst
- **WHEN** an acknowledgement arrives after queued data while the consumer has not drained
- **THEN** the send completes without waiting for the data consumer

#### Scenario: Interpreted frame fills an empty queue
- **WHEN** a 16 MiB interpreted text frame with event metadata arrives at an empty queue
- **THEN** the consumer can receive its original text, payload and routing metadata
- **AND** any further positive-byte frame arriving before it drains exceeds the byte budget

#### Scenario: Genuine overflow
- **WHEN** the event cap would be exceeded or a frame exceeds the byte budget outside the empty-queue metadata allowance
- **THEN** the connection fails with an account-neutral local-buffer classification
- **AND** pending sends and the connection are finalized while unrelated connections remain usable
