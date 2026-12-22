# Synthetic world and baseline census

Synthetic data • Portfolio simulation

The client, project, worker, invoice and task records are invented. All monetary values refer to simulated USD cents. Contributor effort, skill pools, quality labels and review decisions originate in the generator. Measurements of file sizes, elapsed time, database counts, invariant failures and HTTP responses come from executions.

## Named application namespaces

```sh
python3 atlasctl.py seed --profile full --seed 42
python3 atlasctl.py validate --name full
python3 atlasctl.py validate --name full --baseline --output evidence/world/chronological-cli-validation.json
python3 atlasctl.py restore-labels --name full
```

Fresh full and stress namespaces use chronological v5. The CLI reads the stored generator version for existing namespaces and preserves their signed data. To create a separate v2 full from scratch, specify a new name and `--generator-version 2`. A fresh default demo uses the 5,000-attempt v2 operating fixture. The signed stress evidence and archived full research model also use v2. Each new chronological application namespace keeps a source-only signed baseline; normal startup and reset initialize the operational tables in its disposable live copy. Job-created fresh full populations follow the same default.

Chronological namespace validation checks the signed baseline and current working copy. The `--baseline` view independently verifies the immutable source alone, including its schedule signature. `restore-labels` reconstructs missing private labels from the baseline configuration in both restricted sidecars. The ordinary operational backup carries no truth labels. File access to the protected local evaluation tables is required for offline training.

## Reproduce the original population

Run commands from the project root using the environment prepared by the main setup command. On Windows, replace `.venv/bin/python` with `.venv\Scripts\python.exe`.

```sh
.venv/bin/python scripts/generate_world.py --profile demo
.venv/bin/python scripts/generate_world.py --profile full --seed 42
.venv/bin/python scripts/generate_world.py --profile stress --seed 42
.venv/bin/python scripts/validate_world.py data/world-v2-full/atlas.sqlite --baseline --report evidence/world/full-validation.json
.venv/bin/python scripts/validate_world.py data/world-v2-demo/atlas.sqlite --baseline --export fixtures/sample-v1
.venv/bin/python scripts/world_performance.py data/world-v2-full/atlas.sqlite
.venv/bin/python scripts/stress_anomaly.py data/world-v2-stress/atlas.sqlite
.venv/bin/python -m pytest tests/test_world.py
```

Each named population has its own database under `data/world-v2-<profile>`. A partially written run resumes at its last committed ten-attempt group. Reuse the same configuration and database path. A different seed, profile, reporting cutoff or distribution requires a new path. Generation rejects partial-size overrides for fixed profiles. For arbitrary multiples of ten use `seed(conn, "tiny", volume=n)`. `chunk_size` changes transaction size. `end_date` selects a closed month-end. `locale`, `defect_rate`, `time_sigma` and `seed` are explicit generator parameters recorded in the baseline manifest.

## Original v2 population logic

The default calendar runs from 1 June 2025 through 30 November 2026 inclusive. The economic clock begins at midnight UTC on 1 December 2026. Northstar starts 42 days before the clock and its delivery date is 56 days after project start. Its 15 domain quotas sum to 50,000. It competes with projects of unequal size for workers. Finish dates and coverage do not enter the synthetic correctness label.

Deterministic random streams separate staffing and demand, effort, defect injection and review outcomes. Stream seeds depend on the seed, channel and fixed event-group ID. Work is concentrated on weekdays, with low weights for three common holidays. An injected order spike increases daily volume by a factor of 1.6 and shifts demand toward harder cases. Employees have UTC shift offsets, start dates, skill grades, part-week availability and, in a subset of rotations, end dates. Allocation prefers domain competence among sampled available workers. It falls back to an available generalist. This historical generator does not enforce a per-person daily concurrency calendar. Its parameters are modeling assumptions.

Active effort follows a capped lognormal distribution conditioned on domain, difficulty, experience, skill, and recorded tool latency. Queue time uses a separate exponential draw. Source delays increase waiting. Correction follows the original return. Under a capacity shock senior review times lengthen. Fixed-size groups preserve the exact benchmark allocation and can produce periodicity in ID order. Sample by a randomized stable task key for inferential studies.

For each ten submissions, six receive a primary human decision, one of those receives a second independent decision, and four receive no human decision. Automated failures and pending work remain outside acceptance. Independent reviewers disagree on some cases and no accepted historical submission lacks supporting human review. A returned first attempt can receive a corrected second attempt. Cost is accrued at each submission and review even when work fails. Simulated revenue accrues once at client acceptance of an identified delivered task. Two payments per group settle selected earned lines. A settlement can include a correction for the same beneficiary. The remaining accruals stay outstanding. Payment cash flow and earned expense are separate grains.

Calendar, organizational and contract setup precede task creation. Each group writes work items, attempts, reviewer decisions, expenses, optional client delivery and settlements inside a transaction. The append-only interactive action log uses actual audit time as well as the economic clock. All generator history is UTC. The model includes hourly agreements and per-task agreements, an effective-dated rate increase and a temporary overtime multiplier. Each labor or review line is rounded to whole cents with Python round-to-nearest, ties-to-even.

## Privacy and regeneration

Operational tables contain submitted answers, public source references, votes and amounts. The seed writer alone attaches the instructor store during generation. The protected companion file uses mode 0600 on supported filesystems. Its `truth` table maps attempt IDs to simulated correctness and a cause category. A separate `injections` table records expected symptoms and temporal boundaries. Serving connections attach only the operational database. When copying a namespace for instructor evaluation, copy its protected companion separately with equivalent access permissions. Never include it in client packages. Synthetic data may be retained locally until a named disposable namespace is reset or removed. Operational exports preserve the source snapshot; superseding actions create new versions.

## Source fixtures

The published fixtures under `fixtures/media` include invoice and inventory CSVs, a fictional policy, a chart, a PNG inspection panel, a short generated tone and a timestamped sequence of screen states. `python -m atlas.world_assets` regenerates the six standard media files and writes a local SQLite copy of the inventory. The published inventory CSV contains the same 120 synthetic rows. Audio contains only tones. There is no real speaker, employer document or participant recording. Tabular files demonstrate twelve source cases; chart media illustrates case one. For any historical case, `case_source(case, seed)` rebuilds its underlying lines, counts, evidence and expected calculation. Per-case values are generated lazily. Files are shared by many attempts.

The quarantine directory exercises malformed imports without writing invalid references or contradictory rows to the database. `quarantine_preview` returns row-level issue categories. The versioned engineering sample includes unresolved work, is suitable for internal inspection and carries explicit schema, checksums and population provenance. It does not represent a release signed off by a client.

## Evidence

The files `evidence/world/*-seed-42.json` contain population counts, hardware, software versions, memory, bytes and elapsed times. In each independently signed-off baseline, a canonical SHA-256 covers ordered clients, domains, users, projects, tasks, attempts, reviews, ledger entries, payments, settlements and historical deliveries. The synthetic lead and economic sign-off timestamp are recorded in the database. Hashes detect accidental changes; they do not certify third-party identity. Validation receipts include distribution histograms, monthly volumes, domain coverage, age of unresolved work, cohort/version cross-tabs and an explicit violation count for each invariant.

## Corrected historical delivery gate

Generator v2 rejects empty or whitespace-only source references at historical delivery. A reviewer may still miss a defect; that observation can be studied without recognizing revenue for an ineligible record. An independent check identified 194 historical Northstar deliveries with missing source references in the first full run. The three retained v1 population receipts under `evidence/world/v1` document development history. Current evidence is generated from fresh v2 databases.

## Instructor comparison

A local instructor may reveal one historical label after the lead, QA or operations owner has recorded a hold, remediation or verified investigation with a reason. Choose a submission in that incident's project and cohort. In a local terminal, run `.venv/bin/python scripts/instructor_review.py data/demo/atlas.sqlite --event EVENT_ID --attempt ATTEMPT_ID --reveal` using those actual IDs. The command reads a single protected case and reports relevant configured conditions. It is unavailable to the application router and assistant. Without the event or explicit reveal, the command exits without disclosing labels.

The full fixture intentionally preserves old pending attempts and returned work. Some records reach the entire historical reporting window without resolution. Read backlog aging as a simulated queue exposure, and inspect project-level cohorts before using it as a staffing forecast. The historical generator provides a controlled stress population with an exact review census.

## Calendar-constrained workforce replay

The alternate staffing exercise takes every historical contributor attempt and holds worker identity, recorded active seconds and date of employment fixed. It places work consecutively into local weekday shifts, blocking the worker's absence day, public holidays, retirement/rotation end and the reporting cutoff. The replay uses 09:00 local starts and one-fifth of weekly hours per workday. An attempt retains its observed ID in a separate analytical database with task, project, original estimated readiness, proposed start/finish, queue delay and any unfilled reason.

```sh
.venv/bin/python scripts/replay_shifts.py data/world-v2-full/atlas.sqlite data/shift-scenarios/reproduction.sqlite --report data/shift-scenarios/reproduction.json
```

Across the signed full population, the historical effort intervals overlap a preceding interval for the same worker on 58,529 attempts. The constrained alternative placed 499,992 attempts and left eight without an eligible shift before cutoff or rotation end. It recorded zero overlapping intervals and zero over-capacity worker-days. P90 waiting in the alternative was 1.312 hours, and 494 scheduled attempts finished after the original task due date. These are alternative contributor placements. Baseline reviewer decisions, wages, reported ledger totals and release events continue to belong to the signed historical scenario.

## Two predeclared incident comparisons

```sh
.venv/bin/python scripts/incident_diagnostics.py data/world-v2-full/atlas.sqlite --report evidence/world/full-incident-diagnostics.json --markdown reports/world/incident-investigation.md
```

The fixed comparison windows are expressed as day offsets from the exclusive historical cutoff. The portfolio mix analysis compares offsets 97–75 to 75–53 days, then inspects the next 22 days. The Juniper cohort analysis compares 38–21 to 21–3 days, then reports the last three days. Both use the central first-pass rule and restrict task membership to the authorized projects in scope. For a descriptive interpretation, at least 30 decided tasks are required per comparison period and at least 80% of each period's records must lie in strata present in both. This display threshold is an exploratory convention.

On the full historical portfolio, changes in task difficulty proportions contributed −2.55 percentage points while changes within difficulty tiers contributed +1.34 points. On full Northstar Juniper, changing within-domain/difficulty acceptance rates contributed −21.95 points, with a −0.31 point mix contribution. The three-day follow-up counted 172 first-pass acceptances among 195 decided tasks. The quick fixture has much thinner overlap and the diagnostic reports insufficient Northstar evidence there. Both reports link source tasks, original attempts and actual corrected attempts. The decomposition measures composition and conditional rate differences. It does not identify causality.

## Chronological history

```sh
.venv/bin/python scripts/generate_world.py --profile full --chronological
.venv/bin/python scripts/validate_world.py data/world-v3-full/atlas.sqlite --baseline --report evidence/world/chronological-full-validation.json
.venv/bin/python -m pytest tests/test_world.py -k chronological
```

Generator v3 signs a fresh namespace with the same headcount and fixed attempt/review/payment censuses. It samples source demand, skill, active effort and votes in dated ten-attempt groups, with ten final calendar days available for completing pending work. At booking, each named contributor or reviewer receives a non-overlapping interval on a local 09:00 shift. Employment boundaries, part-time capacity, common holidays and individual absences apply to both roles. When a proposed worker cannot complete a shift before the deadline, another member of that role and cohort can receive the work. The correction of a returned task stays with its original contributor. Capacity exhaustion fails the build before sign-off.

Waiting and active work are recorded separately. Each submitted attempt, independent review, returned correction, delivered version, client decision, earned posting and settlement follows its temporal predecessor. Accruals use the actual worker's effective rate and booked service time. The capacity calendar, payroll dates, client approvals and queues are modeled rules. They are not estimates of real workforce availability. The simulation uses a common holiday calendar across all modeled regions. Source demand on a closed day can queue until the next eligible shift. A closed baseline uses the terminal clearance window to preserve the specified completed event counts.

The native `world_schedule` rows pin worker, task attempt, review or submission identity, ready time, shift date, active start/end and billable work duration. Each generator transaction commits schedule and events together. Resume reads the last committed finish for each worker. Tests compare uninterrupted and resumed content hashes across chunk sizes and detect modification of a booked interval. Independent queries recalculate productive overlaps, closed shifts, daily overcapacity, causal order, service/accrual identity and the signed operational digest. Earlier v2 hashes continue to identify their original ML, diagnostic, cost and performance evidence.

The independent full v3 run signed 500,000 contributor intervals and 350,000 reviewer intervals, with 100,000 settled payments and 201,879 delivered tasks. All 30 validation queries passed in 13.712 seconds, including zero productive overlaps, closed-shift assignments, daily capacity overruns, dependency violations and content mismatches. Generation took 207.337 seconds. The main SQLite file occupied 613,695,488 bytes and the process used 46,350,336 bytes of measured peak resident memory. The signed operational content SHA-256 is `85281fcca4610aca017ab15d64b21e610a9850c306d6fd29e854b3564e8ce445`. See [generation receipt](../evidence/world/chronological-full-seed-42.json) and [independent validation](../evidence/world/chronological-full-validation.json).


## Revised contractual history

Generator v4 retains the capacity calendar and exact censuses. It assigns each group a separately seeded permutation before drawing effort, review outcomes or labels. It selects specialists first. Available peers can take corrections when the first contributor cannot meet the deadline. Larger profiles retain demand through the last open shift. At month-end any final intake arrives overnight. Small custom shapes reserve a short clearance window. A specified age cutoff leaves recent pay outstanding. Per-beneficiary chronological batches settle eligible earned lines for both contributors and reviewers, with the required count of cash transactions. Whole-cent settlements always equal their identified accruals. The data audit preserves this candidate and its original pricing convention.

Generator v5 retains the v4 event process and uses exact rational arithmetic with ties-to-even when applying the effective 5% rate increase, booked seconds, and the 20% overtime supplement. Each service posts a single rounded amount in minor currency units. All subsequent settlement amounts derive from the posted lines. Third-party source material is simulated. For new task packages Atlas freezes public case inputs, includes a per-task source member and verifies the digest of shared synthetic images/audio. Existing archives retain their original bytes.

```sh
python3 atlasctl.py seed --name audited-full --profile full --seed 42
python3 atlasctl.py validate --name audited-full --baseline
.venv/bin/python scripts/generate_world.py --profile stress --generator-version 5 --seed 42 --db data/my-v5-stress/atlas.sqlite --report-dir data/my-v5-stress/receipts
```

Use a fresh namespace name for each comparison. The low-level benchmark script retains its historical v2 default for backward-compatible reproduction. The application CLI defaults to v5 for newly created full/stress namespaces. Independent queries, complete same-seed comparisons, corrected versus historical outcomes, public-input verification and documented realism limitations are in the [data quality audit](../DATA_QUALITY_AUDIT.md).
