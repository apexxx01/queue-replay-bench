# Preregistered queue replay

Frozen on 29 November 2026 before the trial. There are 192 independent queue episodes across six equally represented scripted scenarios. Each episode sends four ordered messages to each of three destinations. A logical tick allows one HTTP delivery attempt across the entire queue. Both schedulers honor Retry-After for a rejected destination and preserve per-destination message order.

Control requires global FIFO. Treatment takes the oldest message whose destination is eligible. The primary occurrence event is within_budget, emitted once when at least ten unique acknowledgements arrive by tick 15 inclusive. A simulated tick has no fixed wall-clock duration. Guardrails are zero duplicates and zero episodes unfinished through the 60-tick observation window. Withhold rollout for a guardrail failure or a native interval spanning zero.

The mix of clean, brief local, long local, global, repeated local and staggered pauses was specified in advance. This is an intentionally balanced load test. Production failure frequencies are unknown. Each episode has its own receiver ledger and SDK identity.
