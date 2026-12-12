# RB-03 — Kubernetes CrashLoopBackOff

## Symptoms
A pod restarts repeatedly, the service returns 502 or 503 errors, and the deployment shows CrashLoopBackOff.

## Diagnosis
Read pod logs and the last termination reason. Common causes are a bad configuration value, a missing secret, a failed health check, or an out-of-memory kill.

## Immediate actions
1. Describe the pod and check events and resource limits.
2. Roll back to the previous known-good image if the failure started after a deploy.
3. Do not delete the deployment; scale it to zero only as a last resort.

## Escalation
Escalate to the on-call engineer when the service is customer-facing and down for more than 10 minutes.

## Prevention
Add readiness probes, set memory requests and limits, and validate configuration in staging before production.
