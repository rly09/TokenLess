API Rate Limiter
Goal
- Implement an API rate limiter that limits each user to 100 requests per minute.
Requirements

* Each user must be limited to 100 requests per minute.
* Health check requests must never be blocked.
* IP addresses must never be logged.
* The implementation must handle two clocks that disagree.

Decisions

* Use a token bucket algorithm instead of a fixed window.
Reason: A fixed window allows bursts at the boundary between two minutes, potentially permitting up to 200 requests in a few seconds.
* Set the rate constant to `100`, not `1000`.
Reason: The agreed request limit is 100 requests per minute.
* Exempt health checks from rate limiting.
Reason: Health checks must never be blocked.
* Never log IP addresses.
Reason: Explicit privacy requirement.

Open questions

* What should happen with admin users?
* How should the token bucket handle two clocks that disagree?
* What clock synchronization strategy should be used?

Next steps

* Test the implementation with two clocks that disagree.
* Implement the complete token bucket algorithm.
* Preserve the health check exemption.
* Ensure IP addresses are never logged.
* Resolve the admin rate-limiting policy.

Facts

* The original fixed-window approach was rejected.
* The current implementation is only a basic starting point.
* Admin behavior has not been decided.
* Clock disagreement testing is the next planned task.

Code
File: src/limit.py

```
RATE = 100  # not 1000
def allow(tokens):
	return tokens >= 1
```

Notes

* Do not assume an admin exemption.
* Do not reintroduce fixed-window rate limiting.
* Preserve all explicitly agreed requirements.
