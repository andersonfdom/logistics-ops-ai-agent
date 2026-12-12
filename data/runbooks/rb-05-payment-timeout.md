# RB-05 — Payment Timeout

## Symptoms
Payment requests time out, orders stay in a pending state, and customers are charged twice or not at all.

## Diagnosis
Check the payment provider status, request timeouts, and idempotency keys. Confirm whether the charge was created before retrying.

## Immediate actions
1. Never retry a payment without an idempotency key.
2. Check the provider dashboard for the transaction before refunding or re-charging.
3. Put affected orders in a manual review queue.

## Escalation
Escalate to finance and the payments team when duplicate charges are confirmed or when timeouts last more than 15 minutes.

## Prevention
Use idempotency keys on every payment call, set explicit timeouts, and add a reconciliation job that runs hourly.
