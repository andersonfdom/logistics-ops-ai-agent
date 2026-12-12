# RB-04 — Database Failover

## Symptoms
Database connections time out, write errors increase, and the primary database is unreachable.

## Diagnosis
Check primary health, replication lag, and connection pool saturation. Confirm whether the failure is the database, the network, or the application pool.

## Immediate actions
1. Promote the replica only through the approved failover procedure.
2. Drain the connection pool and restart it after failover.
3. Verify a write and a read on the new primary before reopening traffic.

## Escalation
Escalate to the database team immediately for any unplanned failover; this is a severity HIGH incident.

## Prevention
Test failover quarterly, monitor replication lag, and keep connection pool limits tuned to the database capacity.
