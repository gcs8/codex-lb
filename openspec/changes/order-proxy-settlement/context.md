A request can try more than one account under the same API-key reservation. Each failed attempt retains its pending health updates until the reservation owner confirms settlement. For example, when Files retries on a second account after a failed refresh, the API route releases its reservation before applying the first account’s error.

A bridge receiver can reject a forwarded compact request during selection. The origin still owns cleanup in that case. Once the receiver has selected an account, a terminal budget error uses the receiver’s cleanup acknowledgement so the origin can consume the terminal event without repeating the release.

Durable takeover uses the session ID and owner epoch observed by the claimant. Recording a transcript locks its candidate sessions in ID order before locking the operation. Encoding the transcript runs after releasing the database snapshot, and the writer checks ownership again before persisting the result.
