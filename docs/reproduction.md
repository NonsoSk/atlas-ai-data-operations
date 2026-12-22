# Reproduce the Atlas results

Use a disposable checkout for experiments. Some existing verification scripts write reports and evidence in the checkout they run in. The quick operating demo uses generator v2, seed 42, and a separate namespace per run. The full and stress profiles default to v5. All use simulated USD, people and tasks.

## Start with one record

Run `python3 atlasctl.py demo` from a clean checkout with Python 3.14. The [operator guide](operations.md) covers launch, alternate ports, shutdown and recovery. The shortest readback is the lead's dashboard. The [Northstar case study](case-studies/northstar-delivery.md) gives the exact five-role browser replay and ready-to-run SQL for accepted tasks, revenue and cost.

| Question | Newly checked here | Inspect or repeat |
|---|---|---|
| What changed after the corrected delivery? | Freshly seeded v2 demo. Task 5098 added one accepted task, $30.00 revenue and $22.01 cost. The earlier $19.00 cost uses an older price calculation. | [Transaction and SQL readback](assets/evidence/northstar-pilot.json) · [Historical ledger](../evidence/browser/financial-impact.json) |
| How much review capacity is enough? | Recalculated 3,213 workbook cells across 51 cases, and reproduced the separate 1,500-trial forecast. A deterministic ceiling of 50,000 coexists with a 42.7% modeled chance of meeting the target with 39 reviewers. | [Cases and assumptions](assets/evidence/staffing-scenarios.json) · [Recalculation instructions](case-studies/staffing-profitability.md) |
| How well did the QA queue spend a fixed budget? | Regenerated full v3 and v5, fitted two models and compared four review policies and repeated the independent evaluation across five seeds. Both full histories matched their archived source identifiers. | [Versioned results](assets/evidence/quality-review.json) · [Commands, split and caveats](case-studies/quality-prioritization.md) |
| Which agents and speakers actually participated? | Ran two deterministic local policies on 1,000 parameterized cases each. Exercised consent, reviews and withdrawal with a synthetic tone. No provider or native-speaker session took place. | [Independent replay](assets/evidence/benchmark-comparison.json) · [Language workflow](assets/evidence/language-workflow.json) |

## Reconcile profiles at the right grain

The full v5 history covers 10 clients and 30 projects over 18 months ending November 30, 2026. A *work item* is a commissioned task. An *attempt* is a submission. A returned task can generate another attempt, and two reviewers can cast decisions about the same attempt. Each historical delivery identifies a specific attempt. An accepted internal submission and a client-accepted delivery are different events.

| All-project census, seed 42 | Work items | Tasks attempted | Submission attempts | Reviews | Simulated payments | Client-accepted historical deliveries |
|---|---:|---:|---:|---:|---:|---:|
| Full v5 | 493,833 | 493,733 | 500,000 | 350,000 | 100,000 | 187,619 |
| Stress v5 | 987,721 | 987,621 | 1,000,000 | 700,000 | 200,000 | 375,805 |

The full run includes 6,267 later attempts. Its 350,000 review decisions cover 300,000 attempts. The stress row comes from a separate database and answers a scale question. We recounted both preserved source files using read-only SQL and also regenerated the full baseline. The [census](assets/evidence/profile-census.json) links each row to its validation receipt. The [generator guide](synthetic-world.md) explains seeds, versions, quotas and distribution assumptions. The [100-row engineering sample](../fixtures/sample-v1/manifest.json) records its ordered selection, profile and checksums. It is a small v2 example.

Run from the repository root with the project environment installed. Substitute `stress` for `full` to build the separate stress population. Use a new output directory for each version. A macOS v5 full build took 254 seconds here during concurrent experiments.

```sh
run=$(mktemp -d)
.venv/bin/python scripts/generate_world.py --profile full --generator-version 5 \
  --seed 42 --db "$run/full/atlas.sqlite" --report-dir "$run/receipts"
sqlite3 -header -column "$run/full/atlas.sqlite" < docs/examples/profile-census.sql
```

For dashboard totals, execute the [Northstar reconciliation SQL](examples/northstar-totals.sql) on a demo operating database. It aggregates accepted work and costs at their source grains before combining them. The [measurement contract](research/metric-definitions.md) gives the filters, economic clock, numerator and denominator for the other measures.

## Verification on December 22, 2026

| Check | Environment and result |
|---|---|
| Python regressions | macOS arm64, Python 3.14.8. 115 passed, two optional PostgreSQL checks skipped, four subtests passed. 69.35 s. One dependency deprecation warning. |
| PostgreSQL | A separate disposable PostgreSQL 18 cluster ran the opt-in checks and their companions. Four passed, covering storage and HTTP download, in 2.72 s of pytest time. |
| Complete verification | All **17 stages passed** in the isolated review export, including the specialist browser workflows, recovery, replay readback and PostgreSQL. The receipt lists each stage and its runtime. |
| Frontend | Locked npm install from a local cache, TypeScript check, Vite production build and all three Node frontend tests passed. The build reported a bundle-size warning. |
| Operating demo | Verified the shipped client, scoped lead login, research, dashboard, backup, temporary restore and shutdown. Starting from the clean export took 73.98 s with locked packages supplied by local wheels. |
| Browser | Five roles exercised the corrected pilot and restart. Desktop and phone captures show the actual checkout. The 15-screen desktop axe sweep found zero reported violations in the visited states. [Walkthrough and media](northstar-demo.md) |

Use the following commands in a **disposable** checkout. Run `npm ci` for development tests. Install the Playwright Chromium runtime or set `ATLAS_CHROME` to a compatible local executable for the browser replay. The bundled client is sufficient for the ordinary demo.

```sh
.venv/bin/python -m pytest -q tests
npm ci
npm test
npm run build
.venv/bin/python scripts/browser_test.py --port 19324
.venv/bin/python scripts/verify_links.py
```

For the optional registry check, use `.venv/bin/python scripts/verify_pg_registry.py --pg-bin /path/to/postgresql/bin --http` on a POSIX host with PostgreSQL installed. For the full operator suite use `python3 atlasctl.py verify --name demo` on a seeded checkout. Outputs include the test transcript, browser receipt, signed release archive and [17-stage archived verification](../evidence/independent/corrected/final-verification.json). The [local verification receipt](assets/evidence/publication-checks.json) identifies the checks repeated for this documentation.

## Archived platform and performance evidence

The original acceptance matrix recorded 116 passes and one block. The later independent review examined the same 117 requirements and classified **50 verified, 66 partial and one blocked**. Running `python3 scripts/acceptance.py --check` fails on both the unchanged source commit and this review tree. Its guard detects that the archival action evidence predates the current action catalog. The historical register remains frozen. AT-03-03 still needs native Windows execution. There are runtime receipts for macOS and Linux arm64, and for Docker Compose in a Linux guest with both the base and PostgreSQL configurations. A three-OS workflow file and a static Compose check establish configuration only. These results describe a local portfolio simulation. [Independent register](../evidence/independent/requirements.json) · [macOS](../evidence/independent/platform/macos-final.json) · [Linux](../evidence/independent/platform/linux-final.json) · [Windows gap](../evidence/independent/platform/windows.json) · [Base Compose](../evidence/independent/platform/compose-corrected.json) · [PostgreSQL overlay](../evidence/independent/platform/compose-pg-final.json) · [Static check](../evidence/compose-static.json)

The archived v5 full run measured dashboard **P95 250.09 ms** over loopback HTTP with a warm SQLite cache, active worker, 10 separately authenticated leads and 100 requests per route. Fourteen paginated list routes measured 27.31–45.93 ms P95. Browser paint, a WAN, multi-host failover and production concurrency fall outside that test. The archived primary browser suite recorded 78 successful interactions across 73 distinct actions. It observed 52 of 58 catalog actions directly and the six remaining actions in the core and annotation suites. [Dashboard conditions](../evidence/independent/corrected/performance-final-main.json) · [All list routes](../evidence/independent/corrected/performance-final-lists.json) · [Action census](../evidence/independent/corrected/final-primary-actions.json)

Machine-specific directories, hostnames, private-network and SSH identifiers were redacted from 33 historical transcripts and VM receipts. The archived baseline inventory records the checksums of the original bytes at its revision. The publication copy also omits deployment-specific container IDs, labels, and mount metadata from five archived Compose receipts. Service state, health, exit codes and experiment checks remain available. Original archive digests identify the historical files. For production limits and outstanding gaps, see the [readiness assessment](../PRODUCTION_READINESS.md).
