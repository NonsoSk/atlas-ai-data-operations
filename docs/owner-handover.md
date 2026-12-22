# Open Atlas

Open [Atlas on this computer](http://127.0.0.1:8765/), select **Project lead**, then choose **Open workspace**. From a clean clone with Python 3.14, run the following command in the repository root.

```sh
python3 atlasctl.py demo
```

In Windows PowerShell the corresponding command is `py -3.14 atlasctl.py demo`. The native macOS installation and live URL have measured receipts. [Readiness](../evidence/local-readiness.json) · [Clean clone](../evidence/clean-install.json) · [Repository entry point](../README.md)

**Synthetic data • Portfolio simulation**

**Version note.** This handover records the original revision `22976ea`. Consult the [independent audit](../INDEPENDENT_AUDIT_REPORT.md) for corrected release eligibility, cost accounting, research validity, recovery behavior and platform evidence. Historical amounts and model scores below describe that earlier fixture.

For the current portfolio entry point, open the [five case studies](case-studies/index.md) or the [reproduction guide](reproduction.md). All counts and open platform items below belong to the original handover.

## Follow one record

Use the Northstar walkthrough to move from the client brief through the invoice task, independent review, audit, release and client decision. A browser entered 20,800 cents, a reviewer cited the missing 1,250-cent credit, and the corrected 19,550-cent result survived restart in the signed package. The ledger recognized USD 30 once against USD 19 of work for a USD 11 contribution. [Role-by-role demo](northstar-demo.md) · [Ledger and reviews](../evidence/browser/financial-impact.json) · [Executive PDF](../reports/corrected-pilot/executive-report.pdf) · [Incident review](../reports/corrected-pilot/post-incident-review.md)

The 15 workspaces cover executive metrics, client briefs, project planning, workforce, task intake, annotation, QA, expert adjudication, agent evaluation, finance, incidents, dataset and language collection, client delivery, the offline assistant and audit administration. The recruiter walkthrough takes two minutes and the technical walkthrough takes ten. [Walkthroughs](portfolio/walkthroughs.md) · [Case studies](portfolio/case-studies.md) · [Screenshots](../reports/screenshots)

## Evidence by population

| Population or check | Result | Evidence |
|---|---|---|
| Operating demo | 5,000 submission attempts in an isolated working copy. Northstar's 50,000 accepted-task contract is a planning target. | [Scenario](northstar-demo.md) |
| Chronological full history, seed 42 | 500,000 attempts, 350,000 reviews and 100,000 simulated payments across 30 projects and 10 clients. All 30 checks passed. The historical records include 201,879 delivered tasks. | [Build](../evidence/world/chronological-full-seed-42.json) · [Validation](../evidence/world/chronological-full-validation.json) |
| Separately generated stress history | 1,000,000 attempts, 700,000 decisions and 200,000 payments. The missing-evidence rule flagged 48,063 rows including 11,555 simulated false positives. | [Build](../evidence/world/stress-seed-42.json) · [Rule scan](../evidence/world/stress-anomaly.json) |
| Constructed full-contract release | The controlled 50,000-row test froze 500 random audit items. A separate consumer parsed 50,000 rows in each of CSV, JSONL and Parquet and verified package checksums. | [Release audit](acceptance-audit.md) · [Tests](../tests/test_audited_export.py) |
| Migrated full-profile HTTP workload | A retained v2 before-and-after comparison reduced dashboard P95 from 11,068.13 ms to 337.39 ms with 10 authenticated sessions and 100 requests per route. | [Measured miss](../evidence/world/full-tcp-current.json) · [Corrected result](../evidence/world/full-tcp-after-fix.json) |
| Canonical full-profile load test | On the chronological full population the dashboard measured 194.83 ms P95. All 14 paginated module routes met their 500 ms goal, with 26.32–42.44 ms P95 and zero request errors. | [Dashboard and tasks](../evidence/world/chronological-full-http.json) · [All module lists](../evidence/world/chronological-full-lists.json) |
| Offline research | On the signed v3 full-profile sample, Isolation Forest found 302 simulated defects in 925 review slots, compared with 109 from random audit. The held-out test contained 6,166 attempts. Two deterministic programs completed 1,000 synthetic agent cases each, scoring 1,000 and 300 successes. | [Held-out model card](../reports/research/chronological-full/model-card.json) · [Benchmark](../reports/research/benchmark.json) · [Replay verification](../evidence/research/replay-verification.json) |
| Workforce decision | Across 1,500 modeled trials, adding 12 reviewers raised expected accepted volume from 35,849 to 48,029. The alternative met its deadline in 640 trials. The lead can inspect its cost, choose a plan and save the rationale. | [Scenario comparison](../reports/research/simulations.json) · [Editable workbook](../reports/research/northstar-financial-model.xlsx) |

## Acceptance and operation

| Requirement status | Count | Coverage |
|---|---:|---|
| Passed | 116 | All source IDs except AT-03-03 passed within their documented simulation scope. |
| Failed | 0 | The retained performance and historical scheduling failures have verified corrections. |
| Blocked | 1 | AT-03-03 requires native Windows and Linux runner evidence. |
| Unverified | 0 | Environment-specific limits remain documented with their applicable rows. |

The [requirement-by-requirement table](acceptance-matrix.md) contains all 117 source requirements, priorities, implementations, verification steps, evidence and dispositions. The [machine-readable table](../evidence/acceptance-status.json) records digests for selected verification receipts. The [native test transcript](../evidence/test-results.txt), [browser action census](../evidence/browser/primary-actions.json), [accessibility receipt](../evidence/browser/accessibility.json) and [end-to-end verification](../evidence/final-verification.json) show what ran.

The operating service uses SQLite WAL with SQLAlchemy/Alembic migrations. PostgreSQL 18.7 both loads analytical snapshots and serves published release bytes through an optional transactional registry. Tests verified an authorized download, byte-identical retrieval after restart, tenant isolation and consent withdrawal. [Live PostgreSQL receipt](../evidence/world/postgres-release-http.json) Real model providers, speech recognition services, payments, external messaging and cloud deployment require separate configuration or authorization. The Ehugbo collection has no seeded speech or native approvals. [Technical decisions](decisions.md) · [PostgreSQL](postgresql-handover.md)

For a stopped instance, rerun `python3 atlasctl.py demo`. To start a separate disposable copy, use `python3 atlasctl.py demo --name workshop --port 8780`. On a Docker-equipped host, run `docker compose up --build -d` and inspect `docker compose ps`. Native Windows and Linux verification can be run with the supplied CI workflows on those hosts. The operations guide includes exact commands for the named reset, frozen-clock simulation, backup and private restore test. [Runbook](operations.md) · [Portable CI](../.github/workflows/platforms.yml) · [Linux CI](../.github/workflows/test.yml) · [Project progress](../PROGRESS.md)
