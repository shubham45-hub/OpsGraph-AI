# Database Connection Pool Exhaustion

## Symptoms

- Database connection pool exhausted.
- SQL connection acquisition timeout.
- HTTP 503 responses.
- Increased API response latency.

## Possible Root Causes

- Database connection leaks.
- Long-running transactions.
- Excessive concurrent requests.
- Incorrect connection pool configuration.

## Diagnostic Steps

1. Inspect active database connections.
2. Check connection acquisition latency.
3. Review application connection lifecycle.
4. Identify long-running SQL transactions.
5. Compare request volume with pool capacity.

## Recommended Resolution

Fix confirmed connection leaks.
Optimize long-running queries.
Review pool configuration with the database team.
Increase capacity only after validating database limits.

## Verification

Confirm successful database connections.
Check API health and error rates.
Monitor connection pool utilization.