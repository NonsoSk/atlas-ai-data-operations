# PostgreSQL analytical handover

Synthetic data • Portfolio simulation

Use the snapshot to inspect or reconcile the same tasks, attempts, reviews, deliveries and postings in PostgreSQL. PostgreSQL receives an independent, typed analytical schema named `atlas_snapshot_v1`. The running Atlas service uses its SQLite transactions, SQL, local worker queue, permissions and audit logic.

## Export a consistent snapshot

From the repository root, run the exporter against the immutable demo baseline, a current named copy or a generated scale profile. The destination file must be new. It contains internal synthetic workforce and finance records. Local client releases use their own scoped package workflow.

```sh
.venv/bin/python scripts/postgres_snapshot.py data/demo/baseline.sqlite data/pg-handover/first.sql --receipt data/pg-handover/first.json
```

```powershell
.\.venv\Scripts\python.exe scripts\postgres_snapshot.py data\demo\baseline.sqlite data\pg-handover\first.sql --receipt data\pg-handover\first.json
```

The exporter opens a read-only SQLite transaction, streams ordered records into PostgreSQL `COPY FROM STDIN` statements and records SHA-256 and row counts. IDs and money use `bigint`, timestamps ending in `_at` use `timestamptz`, attachments use `bytea`, and large textual data retain Unicode. Explicit columns preserve null, empty string, embedded tabs, newlines and backslashes. The load recreates primary keys, nonpartial unique constraints and foreign keys among the selected tables, plus nonpartial source indexes. The exporter has a fixed relation allowlist and skips authentication material, jobs, instructor labels and blinded assessment keys. The schema supports read-side analytics. Operational update triggers, permissions and job execution live in the application database.

## Verify on an isolated POSIX cluster

Install PostgreSQL server/CLI tools locally and use the existing Python environment. Add `--pg-bin /path/to/postgresql/bin` if the tools are outside PATH. The verifier initializes a temporary cluster owned by the current user, with peer authentication over a private Unix socket. It disables TCP and uses explicit connection parameters. It stops that temporary cluster and removes its scratch directory on exit. It compares every exported table's count and five independent economic and volume totals after replay. The SQL file and JSON receipt remain available.

```sh
.venv/bin/python scripts/postgres_snapshot.py data/demo/baseline.sqlite data/pg-handover/verify.sql --verify-local --pg-bin /Library/PostgreSQL/18/bin --receipt evidence/world/postgres-demo.json
```

## Import into a designated analysis database

An owner can load the export into an explicitly selected local database using psql. Configure that database and account through your normal database administration process. The snapshot opens a transaction and creates a fresh schema. A collision with an existing snapshot schema or another SQL error aborts the load.

```sh
psql -X -v ON_ERROR_STOP=1 -h localhost -d atlas_analysis -f data/pg-handover/first.sql
```

In PowerShell the equivalent file argument is `-f data\pg-handover\first.sql`. The isolated verification command uses POSIX peer authentication. The exported SQL can also be loaded by psql on Windows.

```sql
SELECT kind, SUM(amount_cents) AS gross_cents
FROM atlas_snapshot_v1.ledger
GROUP BY kind;

SELECT COUNT(DISTINCT attempt_id) AS reviewed_attempts
FROM atlas_snapshot_v1.reviews;
```

PostgreSQL documents the client/server copy protocol and cluster initialization options. [COPY](https://www.postgresql.org/docs/18/sql-copy.html), [initdb](https://www.postgresql.org/docs/18/app-initdb.html).

## Verified local runs

PostgreSQL 18.7 loaded the 5,000-attempt demo baseline into a private temporary cluster. All 47 exported relation counts and five economic/volume totals matched the source; loading installed 92 foreign keys. The full historical profile produced a 286,581,734-byte SQL stream in 5.129 seconds. Its separate PostgreSQL replay and reconciliation took 11.511 seconds and matched all 18 full-baseline relation counts and five totals. These runs tested the demo operational schema and the larger historical population, respectively. See `evidence/world/postgres-demo.json` and `evidence/world/postgres-full.json` for each independent receipt.

The subsequently migrated demo exercised 84 allowlisted relations and 176 foreign keys on PostgreSQL 18.7. One governed candidate with twelve source-linked rows and its frozen release were present. All relation counts and five totals matched in the private cluster. Governance includes dated organization and team membership, scoped contracts and rubric dimensions and anchors. Other tables cover specialist adjudication, language review, language lineage, consent permissions, planning, candidate membership and release links. The verified stream was 2,855,506 bytes. See `evidence/world/postgres-final-demo.json`.

Transfer filters omit unverified or withdrawn language samples and their review, annotation and lineage rows. A candidate language member must still match verified project, subject and consent version. Candidate version checksums identify original signed membership even when a transfer withholds records. The receipt records withheld sample and candidate-member counts. Raw draft imports, blinded assessments, audio binaries and authentication records remain on the operational store. Language-bearing release packages are withheld and embedded language contents are removed from exported release manifests. Internal recipients should handle the resulting authorized analytical data at its original scope.

## Optional live signed-release registry

The operating database authorizes each download against the current session, project membership, frozen release version and any consent withdrawal. With the registry enabled, the first authorized read copies the signed package into PostgreSQL in bounded chunks under a durable namespace identity. A transaction publishes the complete object and its digest together. A later authorized read verifies the persisted length and digest before streaming the response. SQLite continues to own task transitions, audit and simulated finance.

On a local machine with Docker Compose, run these commands in the repository root.

```sh
python3 scripts/setup_postgres.py
docker compose -f compose.yaml -f compose.postgres.yaml up --build -d
docker compose -f compose.yaml -f compose.postgres.yaml ps
```

The setup command writes two different generated credentials and their connection files beneath the private, ignored `data/compose-registry` directory. Repeating the command reuses them. The database owner initializes the schema in the one-shot `registry-init` service. The application receives a separate role limited to reading and inserting archive records. PostgreSQL stays on Compose's private network. Open the loopback Atlas URL and sign in with the generated demo credentials from the runbook. Keep a private copy of the credential files with the associated registry volume backups. Stop the stack with `docker compose -f compose.yaml -f compose.postgres.yaml stop`.

For an existing designated PostgreSQL instance, supply the owner's connection URL through `ATLAS_PG_REGISTRY_URL_FILE` and run `.venv/bin/python -m atlas.pg_registry init`. Configure the service with a separate application credential file granting schema usage and read/insert permission on the registry tables. The alternative `ATLAS_PG_REGISTRY_URL` accepts the same SQLAlchemy pg8000 URL. The default demo leaves both unset. [Compose settings](../compose.postgres.yaml) · [Private-credential preparation](../scripts/setup_postgres.py) · [Operator runbook](operations.md)

To repeat the measured native PostgreSQL checks, run `.venv/bin/python scripts/verify_pg_registry.py --pg-bin /Library/PostgreSQL/18/bin --http` on this host. The program initializes and tears down a private test cluster. Replace the bin directory with the local PostgreSQL installation on another supported POSIX host. Set `ATLAS_PG_BIN` to include the check in `atlasctl.py verify`. The separate HTTP test also starts a disposable loopback application. [Transactional result](../evidence/world/postgres-release-registry.json) · [HTTP and consent result](../evidence/world/postgres-release-http.json)
