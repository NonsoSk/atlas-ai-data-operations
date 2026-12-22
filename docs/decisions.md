# Implementation decisions

Synthetic data • Portfolio simulation

## Three trade-offs in the code

These interpretations reconstruct the engineering trade-offs from the implementation and tests. The development log records the sequence of changes.

| Observed choice | What it buys and what it costs |
|---|---|
| Run the operating workflow in a named SQLite namespace. Enable PostgreSQL separately for release bytes or analytical copies. | A local reviewer can launch one command, stop it and restore a disposable project. That exercise establishes neither multi-host write capacity nor failover of the primary database. [Runtime](../atlas/runtime.py) · [Registry readback](../evidence/independent/corrected/final-postgres-release-http.json) |
| Rank suspicious submissions separately from the frozen audit draw. | Risk ranking makes a small investigation team more productive on this synthetic benchmark. An investigator-selected queue overrepresents unusual work, so the release process draws its own sample to estimate quality. [Ranking comparison](case-studies/quality-prioritization.md) · [Release gates](../atlas/releases.py) |
| Freeze the attempt and source in a release. Append a correction as a later version. | A reader can reproduce a prior decision and a client can see a correction. Storage grows with versions, and a later consent withdrawal requires blocking future downloads and following up on copies already delivered. [Pilot trace](case-studies/northstar-delivery.md) · [Consent example](case-studies/language-data.md) |

## Implementation and development notes

- The workspace started empty. The repository is a modular monolith with a locally served web client, Python API and isolated named SQLite namespaces. SQLite WAL, foreign keys, guarded writes and a separate connection per request support the native demo. This implementation does not claim PostgreSQL parity. Docker availability and a native launch are checked independently.
- Seeded source data is retained separately from mutable demo copies. A local password is generated at first run. Login is scoped to the selected local role. The HTTP service defaults to loopback. No external providers run by default.
- Domain code is shared by HTTP, worker and CLI. Store amounts in integer cents and distinguish system audit dates from synthetic economic dates. Use 2026-12-01 as the initial operating clock.
- All people, assignments, ratings and economic events are invented. Benchmarks measure the local deterministic agents on synthetic fixtures. Training scores measure agreement with synthetic labels only.

- PostgreSQL 18.7 interoperability was verified using disposable private clusters. The PostgreSQL snapshots retain types, relations and foreign keys for downstream analytics. The native mutation path remains SQLite. Actual execution receipts are in evidence/world/postgres-{demo,full}.json.
- The signed baseline supports varying independent local effort times. Overlapping historical worker intervals were measured on the full baseline. A separate capacity-constrained shift replay enforces non-overlap and exposes tasks that could not be placed, without rewriting signed historical finance or review outcomes. See evidence/world/full-shift-replay.json.
- Risk-selected work and release audits use separate populations and selection rules. A pilot scope has its own explicitly approved domain quota. The 50,000 full-contract case is tested with a constructed known-answer population; the actual historical Northstar backlog remains below target.
- Signed release packages are assembled on disk in batches of at most 512 records. Parquet is a mandatory installed encoder. One transaction stages immutable package bytes and their digest, then changes the status. HTTP downloads read at most 256 KiB per iteration from a SQLite blob handle after role, project and consent checks. A file-owner with OS access remains a trusted local operator.
- Project portfolios use sums of numerators and denominators. Historical dashboard snapshots retain results and their checksums. Distinct task throughput uses the resolved acceptance time, including append-only expert decisions. A disputed item contributes only once when accepted. For older generated rows the final approving human-review time is used; missing resolution timestamps are excluded.

- Native SQLAlchemy and Alembic upgrades apply the canonical migrations to each named working copy. Revision 0002 adds pre-vote review reservations and scheduled intervals. In-place adoption preserves legacy seeded counts. An injected interruption rolled back both the new tables and the revision stamp, and retry reached the expected head. [Revision runner](../atlas/schema_upgrade.py) · [Migration tests](../tests/test_migrations.py)
- The fully migrated full-profile dashboard originally computed financial totals twice and materialized a ledger union before filtering by project. The corrected calculation uses the indexed source ledger and removes fully reversed entries within the same scope. Dashboard P95 fell from 11,068.13 ms to 337.39 ms for the same ten-user request mix. [Before](../evidence/world/full-tcp-current.json) · [After](../evidence/world/full-tcp-after-fix.json)
- PostgreSQL is also used for live, transactional signed-release storage when explicitly configured. Each live namespace receives a private generation identity. Reset or a copied location starts a new generation. A temporary registry failure returns an explicit service error, and withdrawal is checked again after archived bytes have been verified. The application role has schema usage and insert/read privileges. [Registry](../atlas/pg_registry.py) · [Runtime read path](../atlas/downloads.py)

- The independent audit retained the original v2 and v3 signed populations, then recorded v4 as a source-complete and payroll-calibrated candidate. Fresh full/stress namespaces now use v5 with exact ties-to-even contractual pricing. Existing namespace markers select their original algorithm and content for replay. [Data quality audit](../DATA_QUALITY_AUDIT.md)
