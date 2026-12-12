# RB-08 — Deployment Rollback

## Symptoms
Errors spike after a release, a new feature breaks a core flow, or error rate exceeds the rollback threshold.

## Diagnosis
Compare error rates before and after the deploy, check the change list, and confirm the failing service version.

## Immediate actions
1. Roll back to the previous version; do not try to hot-fix in production first.
2. Verify health checks and error rate after rollback.
3. Freeze further deploys until the root cause is known.

## Escalation
Escalate to the release manager when the rollback itself fails or when customer data is affected.

## Prevention
Use canary deploys, automated rollback on error-rate alerts, and a pre-deploy checklist.
