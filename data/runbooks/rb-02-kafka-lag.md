# RB-02 — Kafka Consumer Lag

## Symptoms
Consumer lag grows steadily, messages age in the topic, and downstream delivery events arrive late.

## Diagnosis
Check consumer group lag, partition assignment, and broker health. Look for a stuck consumer, a slow downstream database, or a rebalancing storm.

## Immediate actions
1. Restart the stuck consumer only after confirming it is not processing a large batch.
2. Scale consumers up to the number of partitions, no more.
3. Pause non-critical producers if lag keeps growing.

## Escalation
Escalate to the platform team when lag exceeds the alert threshold for 15 minutes or when messages are older than 30 minutes.

## Prevention
Set lag alerts per consumer group, keep processing idempotent, and load-test consumers before peak season.
