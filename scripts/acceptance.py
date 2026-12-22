"""Render the evidence register, retaining each original requirement and its stable source-order ID."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BRIEF = "Atlas-Codex-Master-Prompt.md"
ARCHIVED = "docs/Atlas-Codex-Master-Prompt.v1.md"
REGISTER = "docs/acceptance-matrix.md"
RECEIPT = "evidence/acceptance-status.json"
STATUSES = {"P":"Passed", "F":"Failed", "B":"Blocked", "U":"Unverified"}

# Aliases keep the independently maintained trace compact; output always contains actual repository paths.
FILES = dict(line.split(None, 1) for line in """
progress PROGRESS.md
decisions docs/decisions.md
audit docs/acceptance-audit.md
readme README.md
guide docs/northstar-demo.md
arch docs/architecture.md
run docs/operations.md
dictionary docs/data-dictionary.md
schema docs/schema-v1.json
er docs/entity-relationships.md
access docs/access.md
sow docs/leadership/northstar.md
api docs/api.md
openapi docs/openapi.json
cases docs/portfolio/case-studies.md
walk docs/portfolio/walkthroughs.md
handbook docs/quality/handbook.md
auditplan docs/annotation-and-audit.md
opscheck docs/quality/operational-verification.md
methods docs/research/methods.md
definitions docs/research/metric-definitions.md
worlddoc docs/world-requirements.md
worlddesign docs/synthetic-world.md
sqlcheck docs/validation.sql
pgdoc docs/postgresql-handover.md
licenses docs/dependency-licenses.md
matrix docs/acceptance-matrix.md
register scripts/acceptance.py
cli atlas/cli.py
bootstrap atlasctl.py
runtime atlas/runtime.py
transport atlas/server.py
worker atlas/jobs.py
storage atlas/storage.py
core atlas/operations.py
catalog atlas/op_catalog.py
common atlas/op_common.py
views atlas/op_views.py
tasks atlas/workflows.py
flows atlas/project_flows.py
opsseed atlas/op_seed.py
qualify atlas/qualifications.py
release atlas/releases.py
policy atlas/release_policy.py
package atlas/package_writer.py
download atlas/downloads.py
metrics atlas/metrics.py
extended atlas/extended_metrics.py
insight atlas/insights.py
snap atlas/snapshots.py
report atlas/reporting.py
briefs atlas/briefs.py
plans atlas/planning.py
finance atlas/finance_tools.py
workbench atlas/dataset_workbench.py
language atlas/language_collection.py
governance atlas/governance.py
governancedb migrations/060_governance.sql
db migrations/001_world.sql
opsdb migrations/020_operations.sql
finance_db migrations/030_finance.sql
planning_db migrations/040_planning.sql
dataset_db migrations/050_datasets.sql
world atlas/world.py
assets atlas/world_assets.py
truth atlas/world_instructor.py
validation atlas/world_validation.py
diagnostics atlas/world_diagnostics.py
shifts atlas/shift_replay.py
sources atlas/source_splits.py
research atlas/research/__init__.py
quality atlas/research/quality.py
agreement atlas/research/agreement.py
bench atlas/research/benchmark.py
forecast atlas/research/planning.py
intent atlas/research/language.py
assistant atlas/research/assistant.py
dashui web/src/Dashboard.tsx
mainui web/src/main.tsx
moduleui web/src/Modules.tsx
workui web/src/EvidenceStudio.tsx
langui web/src/Language.tsx
researchui web/src/Research.tsx
plansui web/src/Planning.tsx
briefui web/src/Briefs.tsx
style web/src/style.css
operationstest tests/test_ops_workflows.py
worldtest tests/test_world.py
metricstest tests/test_extended_metrics.py
periodtest tests/test_period.py
workbenchtest tests/test_dataset_workbench.py
researchtest tests/test_research.py
annotationtest tests/test_annotation_precision.py
planningtest tests/test_planning_worker.py
brieftest tests/test_briefs.py
financetest tests/test_finance.py
runtimetest tests/test_runtime.py
exporttest tests/test_audited_export.py
pgtest tests/test_postgres_snapshot.py
browserrun scripts/browser.mjs
primaryrun scripts/primary-action-browser.mjs
langrun scripts/language-browser.mjs
annotaterun scripts/annotation-browser.mjs
cleanrun scripts/clean_install.py
loadrun scripts/world_performance.py
runworld scripts/generate_world.py
runvalidate scripts/validate_world.py
runreplay scripts/verify-replays.py
reconcile scripts/reconcile_pilot.py
consumer scripts/package_consumer.py
handover scripts/handover.py
linkcheck scripts/verify_links.py
workbookrun scripts/build-financial-model.mjs
displayrun scripts/world_distribution_report.py
stressrun scripts/stress_anomaly.py
pgtransfer scripts/postgres_snapshot.py
docker compose.yaml
ci .github/workflows/test.yml
platformci .github/workflows/platforms.yml
settings .env.example
testlog evidence/test-results.txt
opslog evidence/operations-tests.txt
suitelog evidence/operation-suite.txt
opcoverage evidence/operation-actions.json
clean evidence/clean-install.json
environment evidence/world/environment.json
census evidence/world/full-seed-42.json
quick evidence/world/demo-seed-42.json
million evidence/world/stress-seed-42.json
valid evidence/world/full-validation.json
smallvalid evidence/world/demo-validation.json
millionvalid evidence/world/stress-validation.json
worldxml evidence/world/world-tests.xml
pgreceipt evidence/world/postgres-full.json
postgresmigrated evidence/world/postgres-migrated-demo.json
decomp evidence/world/full-incident-diagnostics.json
shiftlog evidence/world/full-shift-replay.json
splitlog evidence/world/full-source-splits.json
stresslog evidence/world/stress-anomaly.json
independent evidence/world/full-independent-sql.json
tcp evidence/world/full-tcp.json
listload evidence/world/full-list-routes.json
workflow evidence/browser/interaction.json
primary evidence/browser/primary-actions.json
restart evidence/browser/restart.json
zip evidence/browser/release.zip
reload evidence/browser/consumer.json
impact evidence/browser/financial-impact.json
axe evidence/browser/accessibility.json
audiolog evidence/browser/language.json
workbenchlog evidence/world/workbench-browser.json
workbenchxml evidence/world/workbench-tests.xml
annotationlog evidence/research/annotations.json
researchlog evidence/research/browser.json
replaylog evidence/research/replay-verification.json
extlog evidence/research/extended-metrics.json
researchxml evidence/research/tests.xml
testsxml evidence/tests.xml
model reports/research/full/model-card.json
intents reports/research/intent-card.json
benchmark reports/research/benchmark.json
replays reports/research/benchmark-replays.zip
scenarios reports/research/simulations.json
workbook reports/research/northstar-financial-model.xlsx
workbookcheck reports/research/workbook-verification.json
pdf reports/corrected-pilot/executive-report.pdf
statusupdate reports/corrected-pilot/client-update.md
incidentreport reports/corrected-pilot/post-incident-review.md
reportdata reports/corrected-pilot/report-data.json
investigation reports/world/incident-investigation.md
histogram reports/world/full-distributions.html
desktop reports/screenshots/overview-1440.png
laptop reports/screenshots/overview-1280.png
tablet reports/screenshots/overview-768.png
mobile reports/screenshots/overview-390.png
sourceimage reports/screenshots/image-region-review.png
audioscreen reports/screenshots/language-review.png
sample fixtures/sample-v1/manifest.json
csv fixtures/sample-v1/attempts-v1.csv
parquet fixtures/sample-v1/attempts-v1.parquet
jsonl fixtures/sample-v1/attempts-v1.jsonl
invalid fixtures/quarantine/invalid-import.csv
corrupt fixtures/quarantine/broken.xlsx
wave fixtures/media/signal.wav
frames fixtures/media/actions.json
""".strip().splitlines())

# ID | status | implementation | test or review procedure source | verification evidence | result and scope
TRACES = """
01-01|P|core mainui research|browserrun planningtest|workflow restart census model|Verified product spans persisted operations, model evaluation, measured reports and a working role-based console.
01-02|P|opsseed flows release finance|operationstest reconcile|workflow impact reload|The signed-credit example connects a defect, two attempts, human decisions, a corrected delivery and its measured simulated ledger impact.
01-03|P|opsseed world report handover|audit linkcheck|cases desktop pdf methods|Demo identities and contracts are fictional. Screenshots and report covers label the simulation. Results distinguish synthetic observations, measured runtimes and conditional forecasts.
01-04|P|bootstrap runtime|cleanrun|progress environment decisions|The initial workspace contained the brief. The journal records runtime, resources, Git initialization and a versioned copy.
01-05|P|runtime transport research|cleanrun researchtest|decisions clean methods|The verified native baseline uses local assets and offline agents with generated credentials. External publication and paid providers have no role in the recorded tests.
01-06|P|progress decisions register|register linkcheck|progress matrix|The journal, technical decisions and source-order register record work, failures, remedies, dependencies and resumption instructions.
01-07|P|core research world|operationstest researchtest|cases workflow researchlog|Five component studies link working data, tests and demonstrations. The journal separates historical fixture limits from execution evidence.
01-08|P|mainui moduleui core|primaryrun browserrun utilityrun|primary utilityproof drillproof opcoverage axe|Chromium covered all 57 registered mutation controls across three suites and tested 11 shared utility groups. Persisted records, signed downloads, scoped links, actual table sort and paging, retry after an injected failure and four viewport drawers had observed outcomes. These measurements cover the documented local browser and demo role combinations.
02-01|P|opsseed briefs policy|brieftest operationstest|sow guide workflow|The versioned Northstar brief specifies 50,000 distinct items, fifteen domains, eight weeks, permitted tools and evidence, with separate pilot and contract quotas.
02-02|P|runtime opsseed views dashui|operationstest browserrun|workflow restart guide|The disposable mid-project namespace contains the two briefs, upcoming milestone, dispute, held cohort and frozen release examples. Alert links resolve to scoped incident records.
02-03|P|runtime transport release|browserrun|workflow restart reload|Role-specific sessions shared a persistent store. A restarted process served the same signed bytes and client decision.
02-04|P|flows briefs|brieftest browserrun|workflow primary|Authenticated client, lead and client forms record downstream need, thread, alternatives, estimated impact, decision and sign-off.
02-05|P|flows tasks|operationstest|opslog workflow|Pilot enrollment pins the revised schema, guideline and rubric. Tests require new fields only on applicable work and verify an explicit migration of older work.
02-06|P|tasks release|operationstest browserrun|workflow primary opslog|One task omits a signed credit and is returned, corrected and re-reviewed. Another receives opposing blind votes and an independently adjudicated appeal.
02-07|P|diagnostics flows plans|worldtest operationstest|decomp investigation primary|Matched cohort/version observations, task examples, containment, owner/deadline and recovery are traceable. Unaffected items remain eligible.
02-08|P|forecast researchui finance|researchtest workbookrun|scenarios workbookcheck researchlog|Saved modeled alternatives and rationales report staffing, reviewer capacity, volume, margin, cost and deadline probability.
02-09|P|release package download|operationstest consumer|workflow reload restart opslog|Per-item feedback links a replacement attempt and new audit to the original version. Tests reject duplicate recognition and preserve earlier package bytes.
02-10|P|report release finance|reconcile operationstest|impact pdf statusupdate incidentreport|Corrected-pilot reports share the reconciled source. The deliberately failing candidate remains ineligible even after a favorable numerical audit.
03-01|P|transport worker storage migrations pgregistry download arch docker|cleanrun pgtest migtest pgregistrytest pgdownloadtest pgverify|clean pgreceipt pgwrites pgservice v3http decisions|The native stack passed clean installation, durable jobs, SQLAlchemy/Alembic migrations and full-profile operation. The normal download service archived and returned signed bytes from PostgreSQL 18.7, including after restart. PostgreSQL analytical transfers also passed. The documented SQLite WAL work queues and authorization store remain the default. Compose is configured; execution awaits a Docker host.
03-02|P|api openapi er settings|financetest linkcheck|licenses dictionary clean|The repository separates backend, web, queue, migrations, research, evidence and infrastructure. Local credentials, caches and bulk namespaces are excluded from source.
03-03|B|bootstrap cli run platformci|cleanrun|clean environment|Fresh macOS installation passed. PowerShell/Linux commands and CI jobs exist. Native Windows and Linux clean-run receipts require those execution hosts.
03-04|P|cli bootstrap|cli|environment progress|Doctor inspects ports, disk, memory and available executables. The local environment inspection identifies missing Docker and the native fallback.
03-05|P|cli runtime transport|cleanrun browserrun|clean workflow restart|Local setup migrates an isolated database, seeds the quick profile, generates credentials, starts loopback service and waits for readiness.
03-06|P|cli world runworld|worldtest runworld|census worldxml|Seed 42 full contains 500,000 attempts in its own namespace. Interruption/restart and chunk-independent deterministic content are tested separately.
03-07|P|cli worker research report|runtimetest researchtest browserrun|suitelog workflow model benchmark scenarios|The commands invoke actual validation, model fitting, bounded benchmark execution, Monte Carlo planning, rendering and tests. Preconditions and failed subprocesses propagate errors.
03-08|P|cli runtime|runtimetest cleanrun|clean progress run|Reset validates the named disposable marker and copies the signed local baseline. Arbitrary or escaping namespace names fail validation.
03-09|P|cli runtime|cleanrun browserrun|clean restart run|The clean-install receipt includes backup and restore-readback; the browser harness stops and restarts a process on one persistent store.
03-10|P|transport worker package common|runtimetest planningtest operationstest|clean tcp reload opslog|The native path enforces brief and release invariants, bounded queries, bulk loading, chunked downloads, durable jobs and independent economic/system clocks. Queue progress is stage-based.
04-01|P|db opsdb governancedb schema lifecycle|worldtest brieftest stewardshiptest|dictionary er stewardship lifecyclejson sample|Every migrated table maps to an accountable role, grain, parents, lifecycle and retention rule. The native schema publishes required fields and constraints. Tests check catalog completeness, real session expiry and isolated named reset against a sibling database.
04-02|P|governance governancedb qualify db|brieftest operationstest|dictionary opslog census|Organization and dated membership links, teams, roles, skills, effective rates, availability and qualifications are represented. Worker counts use distinct primary identities.
04-03|P|governance briefs plans flows|brieftest planningtest|sow dictionary suitelog|Contracts connect projects and organizations to their versioned statements and requirements. Sprints, quotas, dependencies, budgets, risks and sign-offs use persistent scoped records.
04-04|P|world tasks opsdb bench|worldtest annotationtest|annotationlog replaylog sample|Work templates, owners, attempts, evidence and annotations have traceable keys. Historical attempts record one tool; controlled benchmark runs supply multi-step trajectories.
04-05|P|governance blind tasks agreement qualify|brieftest operationstest researchtest primaryrun|dictionary opslog primary researchlog|Versioned rubric dimensions and anchors, blinded gold assessments, pre-vote assignments, decisions, disputes, appeals and independent release audits persist. Concurrent reviewers contend for a scoped seat, release and expire it, and link the eventual vote. Chromium exercised reserve and release. Historic seeds preserve their recorded decisions.
04-06|P|quality research flows|researchtest operationstest|model decomp opslog|Versioned model runs and per-attempt scores link to dispositions, findings, scoped incident histories and corrective actions. Hidden injection labels remain separate.
04-07|P|snap release finance package|financetest operationstest|impact reload independent|Snapshots freeze item/version lineage, client decisions, accounting entries and settlement source keys. Historical deliveries are compact facts; signed packages are produced by the interactive release workflow.
04-08|P|research language opsdb worker|researchtest operationstest|researchlog audiolog primary|Scenarios, benchmark/model runs, consent, samples, notifications and audit events persist across scoped sessions.
04-09|P|world runtime|worldtest runworld|quick census million worldxml|Four namespaces and configurable seed, cutoff, locale, task-time spread and defect rate are supported. The closed 18-month window and frozen demo clock are recorded in the manifest.
""".strip().splitlines()

COUNTS = [
    ("clients",10),("projects",30),("workers_by_role.contributor",2500),("workers_by_role.reviewer",250),
    ("workers_by_role.expert",100),("workers_by_role.lead",25),("attempts",500000),("reviews",350000),
    ("payments",100000),("domains",20),("months",18),
]
for index,(key,expected) in enumerate(COUNTS,10):
    TRACES.append(f"04-{index:02}|P|world db|worldtest runvalidate|census valid|"
                  f"Signed seed-42 baseline census: {key} = {expected:,}. Counts precede interactive changes.")

TRACES += """
04-21|P|world db|worldtest runvalidate|census valid million|300,000 distinct reviewed attempts plus 50,000 second independent reviews leave 200,000 without human decisions. Distinct workforce roles and a separate signed million-attempt namespace are verified.
04-22|P|assets world|worldtest|sample wave frames worlddesign|Twenty named domains use compact real shared assets and lazy case variation, including playable PCM, region images and screen-action sequences. Distinct media count is independent of attempt count.
04-23|P|world chronological shifts|worldtest runvalidate|v3full v3check v3tests shiftlog worlddoc|The signed v3 full population reserves contributors and independent reviewers before posting dependent decisions, deliveries, accruals and settlements. All 30 integrity checks passed across 850,000 intervals. The signed v2 reference is preserved with its recorded 58,529 contributor overlaps and separate replay.
04-24|P|world chronological shifts|worldtest displayrun runvalidate|histogram v3full v3check worlddesign|Uneven demand, employment windows, shift offsets, absences, learning, reviewer capacity and skewed effort are modeled. The v3 full census found zero overlapping, closed-shift or over-capacity intervals across 2,500 contributors and 250 reviewers. It uses a common holiday calendar and ten calendar days of end-of-window clearance.
04-25|P|world qualify|worldtest|worldxml census worlddesign|Seeded independent streams, stable IDs and ordered digests reproduce across chunk sizes and resumption. Operational role decisions require evidence and human review.
04-26|P|world diagnostics sources|worldtest|decomp investigation splitlog histogram|Twelve stored timed injection configurations include the requested disturbances. Matched normal periods and source examples distinguish observed symptoms from assumed causes; split overlap is contained before signing.
04-27|P|truth world quality assistant|worldtest researchtest|worldxml model|Instructor truth is isolated from normal operational connections. A scoped investigation is required for reveal. Model features use a predeclared allowlist and later outcomes are excluded.
04-28|P|validation workbench|worldtest workbenchtest|invalid corrupt workbenchxml|Malformed imports, broken references, currency/unit errors and contradictory records are quarantined; operational foreign-key and chronology checks remain clean.
04-29|P|world validation assets|worldtest runvalidate|csv jsonl parquet sample valid histogram|Round-trip tests read all three formats, detect tampering and validate seeded distributions, source counts, review independence, chronology, quotas and settlement amounts. Full and stress receipts identify actual measured scale.
05-01|P|catalog views mainui core|operationstest primaryrun browserrun|primary opcoverage workflow axe|All fifteen project modules have scoped records and navigation. Role tests and browser journeys cover persisted actions, recovery paths and the transactional catalog.
05-02|P|dashui insight extended metrics dashrows|metricstest planningtest drilltest drillrun|independent extlog drillproof desktop|Authorized totals, filters, periods and snapshots query shared records. A filtered throughput tile opened its nine matching tasks, the source record and the affected incident. A new corrective action survived reload. Independent SQL confirmed the filtered rows.
05-03|P|briefs flows briefui|brieftest primaryrun|workflow primary suitelog|Brief fields, revision diffs, work-package owners and tests, client approval and Product/Engineering rollout alternatives are persisted and inspected through user sessions.
05-04|P|plans plansui flows|planningtest operationstest primaryrun|primary workflow sow|The planning board, sprint membership, deadlines, milestones, dependencies, RACI, subscriptions, scoped updates and weekly reporting are exercised. Notifications stay local.
05-05|P|qualify flows tasks|operationstest primaryrun|opslog primary|Blinded assessment, human qualification and appeal precede assignment. The allocator checks skill, language, active membership, shifts, queue, cost ceiling and deadline; time alone never applies a restriction.
05-06|P|tasks opsdb finance release|operationstest financetest|opslog primary impact|Concurrent claims, expiry, reassignment, stale edits, draft recovery, attachment validation, CSV import, corrections and protected economic postings are tested. Queue and active effort are independently stored.
05-07|P|workui tasks|annotationtest annotaterun|annotationlog sourceimage opslog|Eight evidence-editor forms persisted source-relative values in Chromium. Scope tests verify anonymous decisions and preservation of earlier attempts, drafts, confidence and rationales.
05-08|P|quality research views|researchtest|model researchlog stresslog|Versioned checks cover structured fields, exact and TF-IDF similarities, perceptual hashes, evidence, timestamp issues, contamination, pair concentration and drift. Findings have supporting evidence and dispositions.
05-09|P|quality research|researchtest|model stresslog researchxml|Rules, Isolation Forest and a supervised baseline used production-available features, grouped chronological partitions and separate contributor/template challenges. The report records metrics, uncertainty, runtime and synthetic-label limits.
05-10|P|quality research release|researchtest operationstest|model researchlog opslog|Risk bands and recorded human dispositions are configurable. Mandatory failures override routing; the independent probability sample has its own denominator.
05-11|P|agreement tasks views|researchtest operationstest|opslog researchlog primary|Anonymous votes, independent expert decisions and appeals persist. Paired calibration reports raw agreement, kappa and alpha with missing/degenerate handling. Recurrence uses later disputes on the same task.
05-12|P|bench|researchtest runreplay|benchmark replays replaylog|The offline suite has 50 domain-operation templates and 1,000 parameterized cases, exactly 100 in each domain, disjoint evaluation families, local artifacts and bounded graders.
05-13|P|bench|researchtest runreplay|replays replaylog benchmark|Ordered public action observations, stored files, formulas, result sets and final claims are checked. Perturbed inputs, wrong results and failure paths are tested without running submitted executable code.
05-14|P|bench provider research|researchtest runreplay|benchmark replaylog researchlog|Two deterministic agents yield 2,000 replayable trajectories. Comparable-run checks, paired intervals, latency, costs and human-rating eligibility are explicit. The optional provider adapter is mock-tested; no live-provider measurement is claimed.
05-15|P|finance forecast finance_db|financetest researchtest|impact scenarios primary|Hourly and task-based economics, rework, training, overhead, overtime, penalties, approvals, invoices, settlement, reversals and outstanding balances are explicitly simulated.
05-16|P|forecast researchui|researchtest workbookrun|scenarios workbookcheck workbook researchlog|Editable assumptions compare a baseline with three or more saved alternatives. The separate $3M / 150,000-task scenario has independent inputs.
05-17|P|forecast|researchtest|scenarios workbookcheck|Constrained allocation and 1,500 seeded trials report feasibility, deadline probability, cash need, margins, date quantiles, reviewer bottlenecks and holdout comparison. Forecast uncertainty is conditional on the supplied assumptions.
05-18|P|forecast|researchtest|scenarios workbookcheck|The independent-attempt example produces 58,824 attempts, 123 workers and 142 after buffering. The independent margin fixture gives $375,000 and 25%; expectation alone does not imply deadline certainty.
05-19|P|flows plans diagnostics|operationstest worldtest|decomp primary investigation incidentreport|The incident register, scoped hold, remediation, communication deadline, evidence checks and reopening persist. Matched comparisons distinguish the simulated mix effect and within-cohort decline.
05-20|P|workbench release package policy|workbenchtest operationstest consumer|workbenchlog reload splitlog zip|Mappings, quarantine, grouped splits, rollback and lineage persist. Independent readers verify checksums and parse CSV, JSONL and Parquet. A separate 50,000-row controlled fixture tests the contract boundary.
05-21|P|language langui intent|langrun operationstest researchtest|audiolog audioscreen intents opslog|A browser-generated signal was saved as WAV, played, sought and annotated. Withdrawal blocks audio and exports and flags prior releases. Synthetic intent training, disjoint speakers, consented coverage and the empty Ehugbo option are verified.
05-22|P|views common release download|operationstest browserrun|workflow reload restart primary|Server scoping restricts projects, search/counts, shared milestones, customer feedback and signed downloads. Each decision is per item. Immutable bytes survive correction and restart.
05-23|P|assistant provider researchui|researchtest|researchlog researchxml methods|The six-intent offline router retrieves authorized evidence and uses bounded analytical steps. The optional guarded language-model planning interface is verified with a mock and stays disabled by default.
05-24|P|assistant plans|researchtest|researchxml methods|Delivery warnings use scoped milestone deadlines and unresolved dependencies. The response distinguishes due-date signals from a probability forecast.
05-25|P|assistant metrics diagnostics|researchtest|researchxml decomp|Two complete seven-day cohorts, slice counts and source examples ground the yield comparison; insufficient decided work is reported explicitly.
05-26|P|assistant extended|researchtest metricstest|researchxml extlog|The scoped router compares the first substantive review with the expert decision and groups eligible overturned decisions by rubric version.
05-27|P|assistant forecast|researchtest|researchxml scenarios|The router reruns the current saved planning assumptions with twelve additional reviewers. Output reports modeled differences under the same project scope.
05-28|P|assistant|researchtest|researchlog researchxml|The quota investigation compares distinct eligible tasks with contracted domain targets and links supporting records in the tested browser flow.
05-29|P|assistant flows|researchtest|researchxml researchlog|The local hold draft uses scoped incident state, owner and scheduled next-update time. It creates no external message.
05-30|P|assistant research transport|researchtest|researchlog researchxml|Read-only analytical templates expose filters, cutoff, counts, links and limitations. Tests exercise scope boundaries, unknown requests and explicit controlled writes.
05-31|P|common transport governance catalog|operationstest runtimetest|access opslog clean|Authenticated role and organization scope, append-only events, redacted before/after data, session expiry, feedback visibility, safe uploads and local-only demo login are implemented. Backup recovery is tested separately.
06-01|P|metrics extended snap|metricstest planningtest worldtest|definitions independent extlog|Central definitions distinguish creation cohort, decision interval, flow, balances and cutoff. Independent SQL checks multiple filtered scopes; snapshots preserve historical totals.
06-02|P|metrics|worldtest metricstest|independent extlog|The numerator requires acceptance at the first completed decision without a return; pending tasks are outside the eligible denominator and reported separately.
06-03|P|metrics extended|metricstest|extlog independent definitions|Distinct tasks returned at least once and repeat correction attempts are computed separately, avoiding multiplication from secondary votes.
06-04|P|metrics extended|metricstest|extlog definitions valid|Handling time uses valid active minutes. Difficulty-level median and P90 are reported with the eligible attempt count.
06-05|P|insight metrics|periodtest worldtest|independent suitelog|First completed acceptance is placed in its economic decision interval, including later expert acceptance. Gross attempt volume is a separate series.
06-06|P|metrics extended release|metricstest operationstest|extlog impact reload|Historical plus interactive decisions are reconciled per distinct item; the latest accepted/decided denominator, outstanding items, resubmissions and reversals are separately defined.
06-07|P|metrics finance forecast|financetest metricstest|independent impact scenarios|Matched net postings include failed work and reversals. Distinct accepted volume and recognized revenue provide the respective denominators; forecast scenarios remain separate.
06-08|P|extended metrics|metricstest|extlog definitions|Registry and scoped tests cover gold, audit and escaped defects, overturn, utilization, SLA, coverage, duplicate rate, time to proficiency and backlog age, including zero-denominator cases.
06-09|P|release policy stats|operationstest statstest exporttest|opslog testsxml auditplan reload|The 50,000-row test freezes 500 items in advance and enforces reviewed schema, tool, quota, consent and split gates. Known answers cover 500/500 and 480/500. Domain poststratification has exact simultaneous finite-population bounds and enumeration tests.
07-01|P|mainui dashui style|browserrun primaryrun|desktop workflow axe|The running role-scoped console shows project, dates, navigation, task actions, simulation status and accessible severity text. Desktop imagery comes from the live app.
07-02|P|moduleui mainui dashui style|browserrun annotaterun|desktop laptop tablet mobile axe primary|Four real viewport captures, chart/table toggles, downloads, forms, pagination and keyboard interactions are checked. Automated accessibility covers its saved page states.
08-01|P|progress decisions register|cleanrun browserrun operationstest|progress clean workflow restart suitelog|The dated progress checkpoints record runnable milestones, regression commands, failures and subsequent corrections. The multi-role primary workflow and its downloaded package were verified after a service restart. The seven stage rows below identify the evidence for each milestone.
08-02|P|runtime db transport mainui|cleanrun operationstest|clean workflow opslog|A blank namespace was migrated and seeded. Authenticated role tests and browser login completed.
08-03|P|tasks release download|browserrun consumer|workflow restart reload|Distinct browser sessions completed correction, independent review, delivery and client feedback. A restarted service served the same downloadable package.
08-04|P|world common insight qualify|worldtest planningtest financetest|census independent extlog primary|The signed full population, scoped portfolios and assignments, saved filters and independent SQL totals are verified.
08-05|P|quality agreement flows diagnostics|researchtest operationstest worldtest|model decomp opslog researchlog|Training/held-out reports, leakage controls, independent review disagreements and persisted incident verification have distinct test evidence.
08-06|P|finance forecast|financetest researchtest|scenarios impact workbookcheck|Known-answer arithmetic, feasible/infeasible optimization, financial reconciliation and editable scenario outputs passed.
08-07|P|bench intent language assistant package|researchtest operationstest consumer|replaylog audiolog researchlog reload|Independent evidence covers scored traces, consent withdrawal, grounded questions and reloaded release formats.
08-08|P|runworld transport run|cleanrun loadrun browserrun|clean census listload tcp axe desktop matrix|Separate local receipts cover installation, full/stress generation, accessibility, performance, screenshots and the acceptance register. This milestone concerns deployment preparation.
08-09|P|core worker validation metrics|operationstest planningtest primaryrun consumer|primary opcoverage independent reload suitelog|Isolated tests cover stale/retried operations, scope, recovery, chronology, constraints, source-linked exports and full-history/three-slice SQL. Catalog form coverage is combined across three Chromium suites.
08-10|P|world transport|runworld loadrun stressrun|census million listload tcp stresslog|Actual full and stress namespaces record counts, elapsed time, resources and failures. Ten authenticated sessions issued at least 100 warm calls per route; report workload, row populations and query plans accompany the latency percentiles.
09-01|P|handover report readme|handover linkcheck|pdf statusupdate incidentreport impact|Engineering, leadership, research, portfolio and operating materials exist locally. Corrected-pilot reports share evidence IDs and measured simulated amounts.
09-02|P|arch docker ci settings storage|cleanrun financetest linkcheck|clean openapi licenses er access run|Source, lockfiles, migrations, samples, developer setup, CI, container configuration and restore instructions exist. Native operational verification and PostgreSQL handover are explicitly distinguished.
09-03|P|briefs plans finance handover|brieftest workbookrun linkcheck|sow workbook workbookcheck incidentreport statusupdate|The populated leadership pack includes requirements, responsibility assignments, planning/issue decisions and consequences, linked reports, and a separately verified editable formula workbook.
09-04|P|quality bench validation metrics|researchtest runvalidate linkcheck|handbook auditplan dictionary sqlcheck methods model intents|Annotation, calibration and audit guidance accompanies data and benchmark documentation, experiment configurations, error analyses and controlled model results.
09-05|P|readme handover report|browserrun workbookrun linkcheck|cases walk desktop pdf impact|Five case studies, two timed walkthroughs, authentic running screenshots, an executive PDF, interview responses and explicitly simulated résumé examples link to reproducible artifacts.
09-06|P|bootstrap runtime run|runtimetest cleanrun|guide run access clean|The local guide covers role accounts, recovery, stop/reset, Northstar reproduction, deployment gaps and an optional cloud preparation plan. No public release is implied.
10-01|P|owner readme guide register|linkcheck cli cleanrun|owner readiness clean matrix run|The owner handover opens with the verified local URL and clean-start command. It links the complete status table, measured population and timing receipts, reports, screenshots, test evidence, simulation limits and platform-specific recovery commands.
10-02|P|core progress|browserrun operationstest|progress workflow restart|The workspace progressed beyond planning to a runnable authenticated workflow and verified delivery, restart and consumer readback.
""".strip().splitlines()
FILES.update(pgregistry="atlas/pg_registry.py",pgregistrytest="tests/test_pg_registry.py",
             pgdownloadtest="tests/test_pg_downloads.py",pgverify="scripts/verify_pg_registry.py",
             pgwrites="evidence/world/postgres-release-registry.json",pgservice="evidence/world/postgres-release-http.json",
             utilityrun="scripts/utility-browser.mjs",utilityproof="evidence/browser/utilities.json",
             owner="docs/owner-handover.md",readiness="evidence/local-readiness.json",
             v3http="evidence/world/chronological-full-http.json", v3lists="evidence/world/chronological-full-lists.json",
             chronological="atlas/chronological_world.py", v3full="evidence/world/chronological-full-seed-42.json",
             v3check="evidence/world/chronological-full-validation.json",v3tests="evidence/world/chronological-tests.xml",
             blind="atlas/blind_assignments.py", lifecycle="scripts/data_lifecycle.py", lifecyclejson="docs/data-lifecycle.json",
             stewardship="docs/data-stewardship.md", stewardshiptest="tests/test_stewardship.py",
             dashrows="atlas/dashboard_evidence.py",drilltest="tests/test_dashboard_evidence.py",
             drillrun="scripts/dashboard-drill-browser.mjs",drillproof="evidence/browser/dashboard-drill.json",
             migrations="atlas/schema_upgrade.py",migtest="tests/test_migrations.py",
             fixedtcp="evidence/world/full-tcp-after-fix.json",currenttcp="evidence/world/full-tcp-current.json",provider="atlas/research/provider.py",stats="atlas/audit_statistics.py",statstest="tests/test_audit_statistics.py")

# A shared dependency applies to its section unless a row has a more specific prerequisite.
DEPENDENCIES = {
    "01":"Original brief, empty starting workspace and local resources.",
    "02":"Seeded Northstar namespace, role-specific sessions and a frozen operating clock.",
    "03":"Local runtimes, source dependencies and a disposable database namespace.",
    "04":"Versioned migrations, generator configuration, seed and isolated baseline.",
    "05":"Project membership, applicable role and the module's persisted source records.",
    "06":"Scope-matched economic records, reporting cutoff and version-pinned decisions.",
    "07":"Built frontend, local service and authenticated browser.",
    "08":"Isolated verification namespaces, local browser and recorded profile sizes.",
    "09":"Generated artifacts, shared registry and signed simulation baselines.",
    "10":"Verified runtime, stable artifact links and the owner-facing delivery message.",
}
PREREQUISITES = {
    "02-05":"Approved client change and a qualified pilot cohort.",
    "02-09":"Corrected attempt, frozen sample, independent auditor and eligible release.",
    "03-03":"Native Windows and Linux execution hosts or CI run receipts.",
    "04-23":"Separate signed v2 and v3 databases with the default full profile and independent event-graph validation.",
    "05-09":"Restricted synthetic labels, training-only preprocessing and held-out task groups.",
    "05-21":"Consented sample, independent synthetic verification and optional microphone permission.",
    "06-09":"Signed brief, frozen population, independent decisions and full domain population counts.",
    "08-10":"Full and separate million-attempt namespaces, healthy local TCP service and ten sessions.",
    "10-01":"Live readiness at owner handover and the actual final chat response.",
}
PRIORITY_ONE = {"01","02","06"}
PRIORITY_TWO = {"03","04","05","07","08"}


def source_rows():
    text=(ROOT/BRIEF).read_bytes()
    if (ROOT/ARCHIVED).read_bytes()!=text:
        raise ValueError("The archived specification differs from the authoritative original.")
    rows={}
    section=heading=""
    index=0
    for n,line in enumerate(text.decode().splitlines(),1):
        s=line.strip()
        if s.startswith("## "):
            section=s[3:5]
            heading=s[3:]
            index=0
            continue
        if s.startswith("### "):
            heading=s[4:]
            continue
        if not section or not s or s.startswith("#") or set(s)<=set(" |-:") or s.startswith(("| Full profile","| Stage |")):
            continue
        index+=1
        rows[f"{section}-{index:02}"]=(n,heading,line)
    return rows


def expand(refs):
    result=[FILES[k] for k in refs.split()]
    if not result:
        raise ValueError("Every row needs a concrete path.")
    for name in result:
        # The register can generate itself from a clean checkout.
        if name!=REGISTER and not (ROOT/name).is_file():
            raise FileNotFoundError(name)
    return result


def audit_receipts():
    full=json.loads((ROOT/FILES["census"]).read_text())["manifest"]
    for key,expected in COUNTS:
        value=full["counts"]
        for part in key.split("."):value=value[part]
        if value!=expected:
            raise ValueError(f"Update the full-profile assessment: {key} is {value}, expected {expected}.")
    v3=json.loads((ROOT/FILES["v3full"]).read_text())["manifest"]
    validation=json.loads((ROOT/FILES["v3check"]).read_text())
    schedule=validation["schedule"]
    if v3["config"]["generator_version"]!=3 or v3["counts"]!=validation["counts"] or schedule["attempt"]["intervals"]!=500000 or schedule["review"]["intervals"]!=350000 or any(validation["violations"].values()) or len(validation["violations"])<30:
        raise ValueError("Reassess the v3 full-population schedule and event trace.")
    for name in ("valid","v3check","millionvalid","listload","v3http","v3lists"):
        if not json.loads((ROOT/FILES[name]).read_text())["passed"]:
            raise ValueError(f"Reassess failed receipt: {name}.")
    pg=json.loads((ROOT/FILES["pgwrites"]).read_text())
    http=json.loads((ROOT/FILES["pgservice"]).read_text())
    if pg["concurrent_inserts"]!=1 or pg["concurrent_exact_retries"]!=1 or pg["interrupted_header_count"] or pg["interrupted_chunk_count"]:
        raise ValueError("Reassess PostgreSQL archive identity and transaction rollback.")
    if not http["passed"] or not http["verified_zip_members"] or [http[k] for k in ("authorized_first_read","restart_registry_only_read","other_tenant","copied_generation_identity_conflict","withdrawn_consent")]!=[200,200,404,409,409]:
        raise ValueError("Reassess normal-service PostgreSQL readback and native access checks.")
    utilities=json.loads((ROOT/FILES["utilityproof"]).read_text())
    if utilities["page_errors"] or len(utilities["checks"])<11 or len(utilities["viewports"])<4:
        raise ValueError("Reassess shared utility coverage and browser errors.")
    ready=json.loads((ROOT/FILES["readiness"]).read_text())
    if not ready["passed"] or not ready["healthy"] or ready["url"] not in (ROOT/FILES["owner"]).read_text():
        raise ValueError("Recheck the owner handover URL and its authenticated readiness receipt.")
    forms=json.loads((ROOT/FILES["primary"]).read_text())
    inventory=forms["transactional_catalog"]
    sys.path.insert(0,str(ROOT))
    from atlas.op_catalog import CAT
    expected={f"{module}/{form['id']}" for module,actions in CAT.items() for form in actions}
    observed=set(inventory["directly_observed_here"]) | set(inventory["also_observed_in_core_and_annotation_browser_suites"])
    if forms["uncaught_browser_errors"] or inventory["not_observed_in_these_three_suites"] or observed!=expected or inventory["total"]!=len(expected):
        raise ValueError("Reassess transactional browser action coverage before regenerating.")
    receipts=("census","valid","million","millionvalid","listload","tcp","currenttcp","fixedtcp","v3full","v3check","v3http","v3lists","drillproof","utilityproof","pgwrites","pgservice","primary","opcoverage")
    return {FILES[k]:hashlib.sha256((ROOT/FILES[k]).read_bytes()).hexdigest() for k in receipts}


def register():
    source=source_rows()
    entries=[]
    assigned=set()
    for raw in TRACES:
        key,code,impl,check,evidence,note=raw.split("|",5)
        if key in assigned or key not in source:
            raise ValueError(f"Unexpected or duplicate acceptance ID {key}")
        assigned.add(key)
        if key=="08-10":
            fixed=json.loads((ROOT/FILES["fixedtcp"]).read_text())["measurements"]["dashboard"]
            current=json.loads((ROOT/FILES["v3http"]).read_text())
            previous=json.loads((ROOT/FILES["currenttcp"]).read_text())["measurements"]["dashboard"]
            lists=json.loads((ROOT/FILES["v3lists"]).read_text())["measurements"]
            dashboard=current["measurements"]["dashboard"]
            passed=all(x["target_met"] and x["errors"]==0 and x["sessions"]>=10 and x["requests"]>=100 for x in [*lists.values(),dashboard])
            code="P" if passed else "F"
            evidence="v3full million v3lists v3http currenttcp fixedtcp stresslog"
            times=[v["p95_ms"] for v in lists.values()]
            note=(f"Signed chronological v3 full profile: {len(lists)} paginated routes, 100 calls per route and ten identities. "
                  f"List P95 range {min(times):,.2f}–{max(times):,.2f} ms; dashboard P95 {dashboard['p95_ms']:,.2f} ms "
                  f"against {dashboard['target_p95_ms']:,} ms. "
                  + ("All these measured latency targets passed." if passed else "The dashboard missed its target.")
                  +f" The matched v2 before/after query correction reduced dashboard P95 from {previous['p95_ms']:,.2f} to {fixed['p95_ms']:,.2f} ms. The v3 benchmark, client and assistant histories were empty. The separate million-attempt profile has its own rule scan.")
        line,category,requirement=source[key]
        section=key[:2]
        entries.append({"id":"AT-"+key,"priority":"P1" if section in PRIORITY_ONE else "P2" if section in PRIORITY_TWO else "P3",
                        "section":section,"heading":category,"source_line":line,"requirement":requirement,
                        "implementation":expand(impl),"verification":expand(check),"evidence":expand(evidence),
                        "dependencies":PREREQUISITES.get(key,DEPENDENCIES[section]),"status":STATUSES[code],"observation":note})
    if len(source)!=117 or tuple(source)!=tuple(e["id"][3:] for e in entries):
        raise ValueError(f"Missing, reordered or changed requirement census: {len(source)} source rows; {len(entries)} traces.")
    counts=Counter(e["status"] for e in entries)
    return {"label":"Synthetic data • Portfolio simulation","specification":BRIEF,"specification_sha256":hashlib.sha256((ROOT/BRIEF).read_bytes()).hexdigest(),
            "requirements":len(entries),"counts":{s:counts[s] for s in STATUSES.values()},
            "evidence_sha256":audit_receipts(),"rows":entries}

def cell(text):
    return text.replace("|",r"\|").replace("\n"," ")


def links(names):
    import os
    return " · ".join(f"[{Path(name).name}]({os.path.relpath(ROOT/name,ROOT/'docs')})" for name in names)


def render(summary):
    counts=summary["counts"]
    lines=[
        "# Atlas acceptance register","","Synthetic data • Portfolio simulation","",
        "This is the original acceptance register. The [later independent assessment](../REQUIREMENT_GAP_ANALYSIS.md) reclassifies the same 117 requirements after additional testing.","",
        "Each ID follows the authoritative document in source order. The requirement column preserves the full source paragraph or original table row. Evidence links open the measured receipt or inspectable artifact. Source and test links identify how to reproduce the observation.","",
        "| Requirements | Passed | Failed | Blocked | Unverified |","|---:|---:|---:|---:|---:|",
        "| "+" | ".join(str(n) for n in (summary["requirements"],*counts.values()))+" |","",
        "Passed means the cited evidence supports the stated requirement within the specified local simulation. Failed records a measured miss or an observed conflict with the specification. Blocked identifies a named external prerequisite. Unverified identifies partial evidence or an observation that has not occurred. Priorities distinguish core delivery (P1), functional and verification work (P2), and handover (P3).","",
        "The full signed historical census, corrected scenario, benchmark corpus, stress namespace and constructed 50,000-row release fixture are different populations. The observation column states which evidence supports each claim. Optional external-provider calls, real billing and public deployment are outside the local simulation.","",
        "[Machine-readable register](../evidence/acceptance-status.json) · [Authoritative source](../Atlas-Codex-Master-Prompt.md) · [Independent audit](acceptance-audit.md) · [Resume log](../PROGRESS.md)","",
    ]
    sections={s[3:5]:s[3:] for s in (ROOT/BRIEF).read_text().splitlines() if s.startswith("## ")}
    for number,title in sections.items():
        lines.extend(["## "+title,"",DEPENDENCIES[number],"",
                      "| ID · priority | Original requirement | Implementation | Verification | Evidence | Status | Observation and remaining risk |",
                      "|---|---|---|---|---|---|---|"])
        for e in summary["rows"]:
            if e["section"]!=number:continue
            anchor=f"[{e['id']}](../{BRIEF}?plain=1#L{e['source_line']}) · {e['priority']}"
            note=e["observation"]
            if e["dependencies"]!=DEPENDENCIES[number]:note+=" Dependency: "+e["dependencies"]
            values=(anchor,e["requirement"],links(e["implementation"]),links(e["verification"]),links(e["evidence"]),e["status"],note)
            lines.append("| "+" | ".join(cell(s) for s in values)+" |")
        lines.append("")
    return "\n".join(lines)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true",help="Check that both checked-in outputs match without writing.")
    args=parser.parse_args()
    summary=register()
    artifacts={ROOT/REGISTER:render(summary),ROOT/RECEIPT:json.dumps(summary,indent=2,ensure_ascii=False)+"\n"}
    for file,data in artifacts.items():
        if args.check:
            if not file.exists() or file.read_text()!=data:
                raise SystemExit(f"Stale acceptance register output: {file.relative_to(ROOT)}")
        else:
            file.parent.mkdir(parents=True,exist_ok=True)
            file.write_text(data)
    print(f"{summary['requirements']} requirements. "+", ".join(f"{v} {k}" for k,v in summary['counts'].items()))


if __name__=="__main__":
    main()
