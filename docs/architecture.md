# Architecture

Synthetic data • Portfolio simulation

The web client and API share one origin. FastAPI serves the compiled React/TypeScript client and a bounded JSON interface. Vite builds the UI. TanStack Query invalidates scoped caches after committed writes, and Recharts renders accessible series with a numeric alternative. SQLite WAL and foreign keys provide the native operational database. Each request has its own connection and transactions guard economic events. Python domain functions are invoked by both the transport and commands.

```mermaid
flowchart LR
    Browser[React console] --> API[FastAPI session boundary]
    CLI[Cross-platform CLI] --> Domain[Domain functions]
    API --> Domain
    Domain --> DB[(Scoped operational database)]
    Queue[Durable local worker] --> DB
    Queue --> Files[Versioned report and model files]
    Generator[Deterministic generator] --> Baseline[(Signed seed)]
    Baseline --> DB
    Generator --> Truth[(Restricted evaluation companion)]
    Training[Offline training command] --> Truth
    Training --> Files
    DB --> Package[Immutable signed-off release bytes]
    Package --> Consumer[Independent package reader]
```

## Follow a request

| Boundary | What happens | Implementation |
|---|---|---|
| Browser → HTTP | A same-origin session selects a role and project. The server scopes reads and authorizes mutations again on receipt. | [React shell](../web/src/main.tsx), [FastAPI dispatch](../atlas/server.py), [action catalog](../atlas/op_catalog.py) |
| Requirement → submission | The approved brief pins requirements. Work items can have successive attempts, each carrying its own answer, source and tool. Independent decisions refer to the attempt. | [Briefs](../atlas/briefs.py), [workflow](../atlas/workflows.py), [review reservations](../atlas/blind_assignments.py) |
| Audit → package | A freeze captures membership and policy. A distinct auditor records an outcome. Publication seals package members and their digests, names the actor and records the release. “Signed” in this project means application sign-off and checksums. There is no third-party identity attestation. | [Release gates](../atlas/releases.py), [package writer](../atlas/package_writer.py), [authorized readback](../atlas/downloads.py) |
| Client → finance | A client decides on a release item. Task-linked entries recognize revenue and separate labor cost, invoicing and settlement. Several reviews can refer to one billed task. | [Client feedback](../atlas/workflows.py), [delivery metrics](../atlas/delivery_metrics.py), [finance](../atlas/finance_tools.py) |
| Request → background work | The queue binds a request key to its owner and payload. A child process claims a lease, checks ownership before completion and stores its result. After three expired attempts the job fails and exposes its status. | [Job queue and recovery](../atlas/jobs.py), [backup and artifact restoration](../atlas/backup.py) |

**Lifecycle.** Read operations bind parameters and check project membership. Mutations validate the role, expected record revision, transition and supporting evidence. An authorized transaction records both the new state and its audit event. A distinct task may contain multiple attempts or independent reviews. The ledger is aggregated independently of reviews. Corrections retain old submissions, original releases, source keys and event order.

**Clock and money.** Economic events use the frozen UTC demo time. Audit entries also retain the real UTC system time and a correlation ID. UI date-time fields are converted to browser local time, while the trend cutoff is an explicit inclusive UTC date. Monetary storage uses integer USD cents. The unit rate for accepted tasks rounds the contract per-task allocation half-up. Counts distinguish paid simulated worker transactions, earned client revenue, invoiced amounts and simulated receipts.

**Namespaces.** Generated databases, private evaluation labels and model binaries are outside source control. The operating namespace is copied from a baseline before interaction. A receipt identifies the seed, version and population. Instructor truth is accessible only through distinct research/teaching paths. The offline assistant has a fixed intent router with predeclared scoped queries.

**Worker.** Named job types, bounded inputs, idempotency keys, leases, retry counts and terminal errors are persisted. A worker claims the next job transactionally and publishes its result only while it owns that execution. Source calculations and reference exports use the same functions as CLI commands. A local SQLite-backed artifact or filesystem path keeps the baseline portable.

**Limits.** Historical benchmark latencies and hosted deployment are separate from API measurements. The in-process worker shares resources with the web service. Use the measured receipts to interpret tested scale. SQLAlchemy and Alembic advance a named operating database under a single write transaction. The live application uses native parameterized SQLite statements and transaction guards. A test migrates blank and seeded stores, injects an interrupted second revision and verifies DDL rollback before retry. [Migration tests](../tests/test_migrations.py) [Entity relationships](entity-relationships.md) · [Dictionary](data-dictionary.md) · [Decisions](decisions.md)

Separate analytical PostgreSQL loads were verified from both native profiles. The bulk snapshot can be queried using ordinary PostgreSQL clients. The source transaction log and operational write invariants stay in the native database. [PostgreSQL handover](postgresql-handover.md)

The queue launches typed jobs in child processes with durable identity and cancellation state. Domain writes and terminal status are committed together. Import jobs require the same operator to preview the identical CSV first. Audit jobs evaluate a frozen version's gates. Generation jobs produce a separate resumable population owned by the job. Declared stages report progress, while long statistical calculations retain running status until their result is complete. Signed releases stream from incremental DB BLOB handles after authorization. Job reports are downloadable only by their owner in the original project.

The optional PostgreSQL registry stores signed release headers and bounded byte chunks in a transaction. An authorized download resolves its namespace, project, release, version and digest against the native record. The service verifies the persisted bytes before sending them to the caller. Consent decisions continue to govern subsequent reads. The native fallback serves the same signed package through the same scoped endpoint. [Registry setup](postgresql-handover.md) · [PostgreSQL application readback](../evidence/world/postgres-release-http.json)
