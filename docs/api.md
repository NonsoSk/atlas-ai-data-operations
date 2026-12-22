# API reference

Synthetic data • Portfolio simulation

The machine-readable contract is available from the running service at `GET /openapi.json` and as [openapi.json](openapi.json). Action fields and permitted modules originate in the same catalog consumed by the web client. Each successful login sets a strict same-site, HTTP-only session cookie. Sensitive result bodies use no-store. Keep the cookie in the calling client's cookie jar.

| Request | Result |
|---|---|
| GET /api/health | Readiness and local role chooser availability |
| POST /api/demo-login | Local-only scoped session, with JSON role |
| POST /api/login | Password-backed session, with JSON role/login and password |
| GET /api/me | Identity, permitted navigation and frozen clock |
| GET /api/projects | Authorized project IDs and their primary domain |
| GET /api/dashboard?project_id=1 | Registered metrics, numerators, denominators, cohort summaries and linkable alerts |
| GET /api/extended-metrics?project_id=1 | Additional governed metrics and handling-time percentiles |
| GET /api/modules/tasks?project_id=1&page=1&page_size=20&q=invoice | Paginated rows, field descriptors and role-allowed list actions |
| GET /api/modules/tasks/123?project_id=1 | Scoped source, pinned version, history and allowed record actions |
| POST /api/modules/tasks/actions/claim | Atomic ownership transition, checked against expected version |
| POST /api/modules/review/actions/vote | Blind vote with reason and precise reference |
| GET /api/package/1?project_id=1 | Signed, immutable ZIP when all access and consent checks pass |
| POST /api/research/ask | Evidence-linked response from the offline scoped intent router |
| POST /api/jobs | Owned durable job with a unique request key |
| GET /api/jobs?project_id=1 | Queue status, attempt count and error details |

A client can inspect the action descriptors to discover inputs appropriate to the role and current lifecycle state. Send `project_id`, `record_id`, the returned `version`, and a stable `request_id` on retried mutations.

```json
{"project_id":1,"record_id":123,"version":1,"request_id":"claim-123-revision-1"}
```

A stale claim or ineligible publication returns HTTP 409. Re-read the record. An unauthorized scope returns HTTP 403 or 404. A malformed field returns 422. For file submissions, the local transport bounds payload size and accepts specific media types, validates signatures or parses text, and preserves a checksum. CSV exports neutralize formula-like fields. Search and SQL filters use bound parameters and allowlisted sort columns. [Permission matrix](access.md)

The selected-project overview can expand to an authorized weighted portfolio, event-time trend, signed metric snapshot or matched-cohort investigation. The candidate workbench supports a mapped preview, commit and immutable restore. Live release publication uses its independent gate path. Scoped audio supports byte-range playback after a fresh consent check. All currently registered operation paths are listed in the generated OpenAPI document.
