---
subject: http-429-retry-after
status: verified
last_verified: 2026-12-06
review_by: 2027-03-06
sources:
  - https://www.rfc-editor.org/rfc/rfc6585.html
  - https://www.rfc-editor.org/rfc/rfc9110.html
---

## Summary
HTTP status 429 "Too Many Requests" is the standard rate-limiting response. It may carry a `Retry-After` header, whose
value is either a date or a number of seconds; the same header also appears on 503 and 3xx responses. A 429 response
must not be cached, and the standard leaves it to the server how it identifies a client and counts its requests.
All findings were read at the RFCs on the date shown; confidence is high.

**Why it matters:** a client that calls a rate-limited API should honour `Retry-After` instead of retrying at once.
**Evidence level:** the RFC texts, read at source; no local measurement.

## Findings
- 429 means the user has sent too many requests in a given amount of time ("rate limiting").
  (source: https://www.rfc-editor.org/rfc/rfc6585.html §4, read 2026-12-06)
- A 429 response MAY include a `Retry-After` header saying how long to wait before making a new request.
  (source: https://www.rfc-editor.org/rfc/rfc6585.html §4, read 2026-12-06)
- Responses with status 429 MUST NOT be stored by a cache. (source: https://www.rfc-editor.org/rfc/rfc6585.html §4,
  read 2026-12-06)
- The specification does not define how the origin server identifies the user or counts requests.
  (source: https://www.rfc-editor.org/rfc/rfc6585.html §4, read 2026-12-06)
- The `Retry-After` value is either an HTTP-date or a number of seconds (`delay-seconds`, a non-negative decimal
  integer). (source: https://www.rfc-editor.org/rfc/rfc9110.html §10.2.3, read 2026-12-06)
- With a 503 (Service Unavailable) response, `Retry-After` says how long the service is expected to be unavailable.
  (source: https://www.rfc-editor.org/rfc/rfc9110.html §10.2.3, read 2026-12-06)
- With a 3xx (Redirection) response, it gives the minimum time the user agent is asked to wait before issuing the
  redirected request. (source: https://www.rfc-editor.org/rfc/rfc9110.html §10.2.3, read 2026-12-06)

## Open
- How common clients and libraries handle the HTTP-date form of `Retry-After` was not checked.
- Rate-limit headers other than `Retry-After` (vendor-specific or draft standards) are not covered here.

<!-- A demo subject for Factstone. Re-read the sources before relying on it. -->
