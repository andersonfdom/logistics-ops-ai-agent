# RB-06 — Cache Stampede

## Symptoms
Cache hit rate drops sharply, the database is overloaded, and response times spike after a cache expiry.

## Diagnosis
Check cache expiry patterns, hot keys, and database CPU. A stampede usually follows a popular key expiring at once.

## Immediate actions
1. Warm the hot keys from a single worker, not from every request.
2. Add jitter to cache TTLs so keys do not expire together.
3. Enable request coalescing or a short stale-while-revalidate window.

## Escalation
Escalate to the platform team when database CPU stays above 80 percent for 10 minutes.

## Prevention
Use TTL jitter, cache warming on deploy, and circuit breakers in front of the database.
