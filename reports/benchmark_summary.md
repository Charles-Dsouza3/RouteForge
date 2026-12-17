# RouteForge routing benchmark

OFFLINE REPLAY | scripted responses, no inference. These timings measure the harness only.

| Strategy | Passed | Quality /5 | p50 ms | p95 ms | Mean ms | Wall s | Tokens |
|---|---:|---:|---:|---:|---:|---:|---:|
| small | 34/34 | 5 | 4.284 | 19.366 | 5.100 | 0.176 | N/A |
| big | 34/34 | 5 | 4.213 | 9.357 | 4.045 | 0.14 | N/A |
| router | 34/34 | 5 | 4.163 | 10.672 | 4.109 | 0.142 | N/A |

SQL and refusals score 5 for correct and 1 otherwise. Tool answers start at 1 and earn one point each for any target fact, all facts, all required successful calls and all required bracketed citations. Matching uses case-insensitive substrings. Extra claims and contradictions need human review.

Sequential, one pass per strategy. Timings include routing and retries, exclude server startup. Six refusals need no inference. Tokens reflect reported usage only.
