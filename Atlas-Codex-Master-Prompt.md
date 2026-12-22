# Atlas | AI Data Operations and Intelligence Platform

## 01 · Your assignment

You are Codex acting as the lead engineer, data scientist, AI evaluation specialist, product designer, QA engineer and Strategic Project Lead for Atlas. Build and verify the working product in the current workspace. Execute this document as the project brief. A plan, scaffold, design prototype or collection of scripts alone is incomplete.

The owner is Emmanuel Hyacinth Ibe. This is an independent portfolio project for technical AI operations roles. A research client must be able to specify a dataset, a lead must turn that brief into an executable plan, distributed experts must create and review work, and the client must receive and evaluate a traceable release. An interviewer should be able to follow a bad record from an executive metric back to its evidence, see who fixed it, and verify the corrected delivery and financial impact.

Use invented organizations, people, contracts and content. Label the demo, reports, screenshots and case studies “Synthetic data • Portfolio simulation”. Never imply employment, endorsement, genuine customers, actual payments, authentic native-speaker validation or real model performance from simulated events. Do not use proprietary employer materials. Distinguish implemented features, measured test results, modeled outcomes and proposed extensions.

### Operating instructions

1. Inspect repository instructions, existing work, git status, available runtimes, storage, RAM and database options. Preserve unrelated work. If the workspace is empty, initialize a clean project. Use the existing package manager when compatible. Keep a versioned copy of this brief in docs.
2. Work autonomously. Choose sensible defaults, document assumptions and proceed. Ask only for decisions that materially block an authorized action. Keep working on independent features. Use local open-source components. No paid services, external messages, public uploads, real payroll, live model calls or cloud resource creation without explicit authorization. Do not require API keys for the baseline experience.
3. Create PROGRESS.md, docs/decisions.md and docs/acceptance-matrix.md immediately. Assign every requirement below an ID, priority, implementation path, automated or manual test, evidence path and status. Identify dependencies and risks. Checkpoint after every milestone with commands run, failures, fixes and the next executable task. Continue through all milestones without waiting for approval after each. If interrupted, resume from verified state and inspect code before repeating work.
4. Deliver thin working paths before expanding features. Use one shared domain model. Keep all five components independently demonstrable with their own tests, data slices and case studies. Do not defer required features to a roadmap. Where execution is genuinely blocked, implement the code and reproducible verification steps, label the gap accurately and continue. Never mark an unrun test as passed.
5. Use actual persistence and computations everywhere. Every visible control must work or explicitly explain a legitimate prerequisite. No decorative toggles, empty navigation, static KPI values, placeholder pages, fake success messages or buttons that only change local state.

## 02 · Product demonstration and acceptance story

Seed a fictional flagship engagement called “Northstar Office Agent” with an interactive client brief. The buyer wants an agent that can reconcile invoices, query databases, analyze spreadsheets and produce decision reports. The engagement requires 50,000 distinct accepted demonstrations in 8 weeks across 15 domains with 98% minimum audited task accuracy. Define quotas, file types, tool allowlists, prohibited shortcuts, handling of missing evidence and the statistical release rule in a versioned contract. This target is a planning constraint. The simulated backlog may reveal a shortfall.

Start the primary demo mid-project. Seed an ambiguous brief, an agreed version, completed batches, an upcoming milestone, pending tasks, a disputed review, a schema change and one batch on hold. Include a guided path from every dashboard alert to the underlying work. Provide a resettable isolated demo copy so actions never damage the original fixture.

The key scenario must run across multiple authenticated sessions and survive a restart.

1. A client requests a new field for tool evidence. The lead records the downstream use, asks for clarification in the in-app thread, estimates cost and timing, compares immediate rollout with phased release, records a decision and obtains simulated client sign-off.
2. A project lead versions the schema, guideline and rubric, assigns training and pilots the change on a small cohort. Old tasks keep their original versions until a logged migration.
3. A contributor submits a demonstration containing a hidden spreadsheet discrepancy. Automated checks identify a possible defect. A reviewer requests correction with evidence. A second reviewer disagrees on a separate borderline case. An expert adjudicates it against the applicable rubric.
4. The lead discovers a decline concentrated in one cohort and guideline version, inspects examples, pauses affected deliveries, assigns remediation and tracks recovery. Unaffected batches continue. Record who owns each action and when the client receives the next update.
5. Finance simulates overtime, extra reviewers and a deadline extension. Show capacity, expected accepted volume, cost, margin and delivery probability for each option. Save the selected plan and rationale.
6. After corrections and an independent audit, publish only the eligible records to a versioned sandbox release. The client can download it, reject a subset with reasons, receive a correction and accept the remainder without duplicate billing.
7. Reconcile the source records, released counts, costs and audit events. Generate an executive report, client update and post-incident review from the same evidence. Provide a second, deliberately failing release that cannot bypass the quality gates.

## 03 · Architecture and developer experience

Default to a modular monolith. Use React, TypeScript, Vite, a consistent accessible component system, TanStack Query and an accessible chart library. Use FastAPI, Pydantic, SQLAlchemy, Alembic and PostgreSQL. Use Python, pandas or Polars, NumPy, SciPy, scikit-learn, statsmodels where useful, and a maintained optimization library. Use a durable background worker for generation, imports, audits, reports, model training and simulations. Redis is optional. Store artifacts locally behind an interface compatible with object storage. Use Docker Compose, locked dependencies, Pytest, frontend tests and Playwright. Document material substitutions and retain equivalent capabilities.

Organize the repository around web, API, worker, shared contracts, migrations, data generation, analytics, model evaluation, tests, infrastructure, docs and reproducible reports. Keep secrets, generated bulk data, caches and model binaries outside source control. Provide .env.example, dependency licenses, architecture and entity relationship diagrams, OpenAPI docs and examples.

Provide a cross-platform CLI, with equivalent documented commands for Windows PowerShell and Linux/macOS. Make these commands or clear equivalents work from a clean clone.

- doctor — check prerequisites, ports, available disk and memory with fixes.
- demo — configure local-only credentials, migrate, seed a small profile, start services, wait for readiness and print the URL and demo access instructions.
- seed --profile full --seed 42 — generate and load the full dataset in a separate namespace with progress and restart support.
- validate, train, benchmark, simulate, test, test-e2e, report, screenshots and verify — run their named functions with meaningful nonzero failure codes.
- reset-demo — reset only a named disposable demo after checking the environment. Never drop an unrelated database.
- backup, restore-test, stop — support reproducible local operation.

Provide a native fallback when Docker is unavailable. Bind the demo to loopback by default. Use migrations, transactions and database constraints for critical invariants. Implement server-side pagination, sorting and filtering, scoped indexes, bulk insert or COPY, streaming export and job progress with cancellation, retries, idempotency and failure details. Store timezone-aware UTC times, show local times and explicit reporting cutoffs, use decimal money or integer minor units and define rounding. Maintain a frozen demo clock for reproducible reports plus an explicit advance-time action. New actions must appear immediately. Separate economic event time from actual system audit time.

## 04 · Data model and synthetic world

Model these entities with primary and foreign keys, ownership, grain, lifecycle, required fields, validation, timestamp rules and retention. Publish the schema, relationships, data dictionary and example records.

- Organizations, users, memberships, roles, scopes, teams, skills, qualifications, schedules, rate histories and availability.
- Clients, contracts, projects, use cases, statements of work, milestones, sprints, budgets, change requests, sign-offs, quotas, risks and decisions.
- Domains, task templates, work items, assignments, attempts, submissions, artifacts, trajectory steps, source references, labels and annotations.
- Guidelines, rubric versions, dimensions, scoring anchors, gold tasks, blind review assignments, decisions, disagreements, appeals, adjudications and audits.
- Validation runs, defect evidence, incident timelines, remediation actions, model versions, risk scores and human dispositions.
- Dataset snapshots, split membership, manifests, releases, release items, client feedback, invoices, credits, payroll accruals, payment transactions and reconciliation entries.
- Scenario inputs, simulations, model runs, benchmark cases, evaluation results, language samples, permissions, consent status, notifications and audit events.

### Reproducible scale

Use seed 42 by default, configurable date, volume, locale, defect rates and distribution settings. Provide tiny deterministic test fixtures, a quick demo with at least 5,000 submissions and every critical workflow, and a full profile. Use an 18-month closed reporting window ending 30 November 2026 by default. Use 1 December 2026 as the starting demo clock. Make the dates configurable.

| Full profile | Required baseline |
|---|---:|
| Enterprise clients | 10 |
| AI data projects | 30 |
| Contributors | 2,500 |
| Reviewers | 250 |
| Subject-matter experts | 100 |
| Project managers | 25 |
| Submission attempts, including rework | 500,000 |
| Completed human review decisions | 350,000 |
| Simulated payment transactions | 100,000 |
| Professional domains | 20 |
| Months of history | 18 |

Count roles as distinct primary worker populations. Add client and administrative users separately. Include Northstar within these totals. A task may have several submissions and several independent reviews. Count distinct accepted task IDs for delivery. Allocate 300,000 distinct reviewed attempts, 50,000 additional independent reviews and 200,000 attempts with no human decision such as automated failures, permitted low-risk automated routing and pending cases. Specify the exact allocation and make it consistent with project policies. Never auto-accept where human review is mandatory. Payment transactions may settle multiple earned line items. Provide a signed-off baseline manifest before interactive changes and a separate million-submission stress profile for anomaly testing.

Include finance, accounting, e-commerce, logistics, procurement, customer support, software engineering, analytics, statistics, marketing, HR, education, legal document classification, insurance, travel, agriculture, manufacturing, energy, public administration and language services. Cover structured tables and unstructured text, documents, charts, images, short synthetic audio, video or screen-action sequences. Generate compact real fixtures that open and can be checked. Use deterministic templates with meaningful variation, reusable source assets and lazy generation for expensive media. Declare coverage and materialized counts. Never claim a million distinct media files based on metadata rows.

### Generation logic

- Generate calendar, organizations, contract constraints, skill pools, capacity, cohorts and work demand first. Simulate assignment, effort, decisions, corrections, review queues, acceptance, delivery and financial events in time order. Derive dashboards from events. Do not generate dashboards independently.
- Use uneven project sizes, domain demand, weekday seasonality, regional working hours, holidays, evolving productivity, realistic absences, onboarding, learning curves, attrition and reviewer bottlenecks. Use positive skewed task times conditioned on difficulty, experience, domain and tool latency. Explain chosen parameters and distinguish assumptions from observed distributions.
- Generate contributor and reviewer variation without treating nationality, language or sensitive characteristics as evidence of misconduct. Use independent random streams for major entities so chunk size and parallelism do not change data. Define stable IDs and deterministic final ordering.
- Inject believable correlated incidents with stored configuration, start/end times, affected cohorts, known causes and expected symptoms. Include a guideline regression, exhausted reviewer capacity, a demand spike, a weak gold task, duplicated prompts, a late-arriving file, missing evidence, cross-split leakage, a noisy automation rule, an attrition shock and a cost overrun. Keep valid difficult examples that resemble anomalies. Include normal comparison periods.
- Keep hidden ground truth and injected defect labels in a separately restricted evaluation store. Exclude these fields, incident IDs, generator flags, outcome timestamps and future-derived values from model features, assistant context, client access and regular reviewer screens. Make the lead perform the investigation before revealing the answer key in an isolated instructor view.
- Put malformed files and invalid foreign keys in quarantine fixtures. Do not corrupt the operational database to simulate errors. Include duplicates, missing IDs, whitespace variants, invalid units, corrupted uploads, timestamp inversions, unsupported currencies and contradictory labels.
- Export versioned CSV, JSONL and Parquet samples, data dictionary, generator configuration, record counts, checksums and validation report. Test referential integrity, valid transitions, chronological consistency, role separation, financial reconciliation, age of backlog, distributions, quotas and same-seed repeatability. Show histograms and cross-tabs that reveal unrealistic artifacts. Never silently shrink the full profile or label a sample run full scale.

## 05 · Required product modules

Build all fifteen modules on the same underlying records. Each module needs a useful landing state, live detail views, actions, permission enforcement, loading and recovery states, and a test that verifies persistence. Make navigation role-specific.

### 1. Executive dashboard

Show portfolio health, contracted value, recognized simulated revenue, cost, margin, distinct accepted volume against target, first-pass yield, audit accuracy, milestone risk, backlog age, rework, workforce utilization and client acceptance. Show time trends, target lines, period comparisons, denominators and data freshness. Filter by client, project, domain, cohort, language, risk, date and version. Cross-filter, drill down to records, save views and share scoped internal links. Allow the lead to create a corrective action directly from an alert.

### 2. Client and requirements management

Capture use case, downstream model behavior, intended dataset consumers, required schema, input examples, diversity matrix, instructions, exclusions, edge cases, service levels, budget, billing, acceptance tests and client contacts. Convert a brief into work packages with an owner, criterion and test for every requirement. Maintain draft, approved and superseded versions, readable diffs, change impact and logged approvals. Include a Product versus Engineering disagreement with alternatives, quantified trade-offs and a final decision.

### 3. Project management

Provide a portfolio list, task board, milestone timeline, sprint planning, dependencies, critical blockers, capacity, assignment, RACI ownership, delivery forecasts, scope changes and weekly reports. Let users move work through permitted states, edit owners and deadlines, add comments, subscribe to alerts and view history. Recalculate risk when dependencies slip. In-app messages and an outbox preview are sufficient for the demo.

### 4. Workforce operations

Support candidate intake, qualification, skill matching, trial tasks, onboarding, training, blinded gold assessments, calibration, shifts, capacity, availability, contributor retention, requalification and appeals. Offer manual and automated allocation with skill, language, conflict, queue, workload, fairness, cost and SLA constraints. Explain assignments and unfilled positions. Prevent reviewing one's own work. Require authorized human review and a recorded reason for restrictions or adverse decisions. Never penalize legitimate slow or accessibility-related work solely from timing.

### 5. Task management

Support individual and bulk creation, import preview and row-level errors, claiming, assignment, expiration, reassignment, priority, deadlines, autosave, attachments, comments, revision history and rework. Implement explicit state machines for work items, submission attempts, review decisions, payouts and releases. Test competing claims, expired locks, double submission, reassignment and stale updates. Prevent lost edits and duplicate economic events. Track productive time separately from queue time and wall-clock time.

### 6. Annotation and review workspace

Provide text classification, evidence spans, pairwise preference with randomized presentation, scoring rubrics, chart QA, image regions, audio segments and timestamped screen-action reviews. Render source material beside instructions and scoring anchors. Include zoom, keyboard controls, playback, seek, draft recovery, confidence, abstention, escalation, rationales and precise evidence references. Blind independent reviewers to earlier votes and hidden labels. Preserve original artifacts and reviewer decisions when corrected versions arrive.

### 7. Automated quality assurance and anomaly detection

Implement schema and required-field checks, exact duplicates, semantic similarity with local embeddings or a clearly labeled offline TF-IDF baseline, perceptual image hashes, invalid time sequences, repeated rationales, PII-like patterns, train/test contamination, unsupported claims, missing tool evidence, gold disagreements, drift and distribution gaps. Add reviewer inconsistency and unusual reviewer/contributor pairing analysis. Give each finding a severity, reason, supporting evidence, rule version and resolution path.

Build an interpretable rules baseline, Isolation Forest and a supervised classifier when labels permit. Use training-only preprocessing, grouped or chronological splits, held-out contributor and template checks, validation-only threshold tuning, a final untouched test set and leakage tests. Compare against random auditing at equal reviewer capacity. Report precision, recall, F1, PR-AUC, ROC-AUC, confusion matrix, calibration, false-positive burden, slice metrics, drift and error examples. Report uncertainty and limits of synthetic labels. Estimate review savings separately from observed runtime. Store the trained model, feature list, configuration and evaluation card. Keep results reproducible without network calls.

Map scores 0–20 to routine sampling, 21–40 to increased sampling, 41–60 to human review, 61–80 to senior review and 81–100 to hold for investigation. Make thresholds configurable. Hard contract failures override scores. Retain an independent probability sample for unbiased quality estimates. Log human overrides, appeals and false positives.

### 8. Expert adjudication

Create dispute queues with evidence comparison, rubric history, explanations, anonymous votes, expert decisions, appeal status, consensus notes and corrective training. Show agreement before and after calibration on comparable samples. Compute raw agreement, Cohen’s kappa for two raters and Krippendorff’s alpha for appropriate multi-rater designs. Handle missing ratings, class imbalance and undefined results. Include an example where high raw agreement hides a weak rubric. Track overturn and recurrence rates.

### 9. Agent evaluation and benchmarking

Build a versioned suite of 1,000 parameterized cases across financial analysis, data science, Excel automation, SQL, document creation, business research, web navigation, software development, statistics and project management. Provide 100 cases per domain with meaningful task variation, difficulty tiers, disjoint task families for evaluation, reference artifacts, allowed tools, scoring code, critical failures and human criteria. Count unique templates and parameterized cases separately. Use a local synthetic website, read-only sample database, controlled task tools and reference document corpus.

Record ordered observations, visible actions, tool arguments with sensitive fields removed, outputs, timestamps, artifacts, costs and final claims. Never request private chain-of-thought. Validate actual workbook formulas, saved outputs, totals, SQL result sets, source citations or final UI states as applicable. Test plausible wrong answers, changed input data, unsupported completion, partial execution, failed recovery and prohibited actions. Avoid running arbitrary submitted code or macros on the host. Use declarative checks and bounded local tools. Disable any executor that cannot be isolated.

Provide at least two deterministic agent baselines, stored replay, a configurable external provider adapter and a local mock for interface tests. Label replay, simulation and live runs separately. Real calls require user opt-in, credentials, cost limits and cancellation. Report paired success differences with confidence intervals, domain slices, latency, tool accuracy, unsupported claims, recovery, failure taxonomy, cost per success and disagreement with human ratings. Include scorecards, regression alerts and trace playback. Never label a simulated agent as a commercial model.

### 10. Finance, workforce planning and profitability

Model hourly and per-task agreements, reviewer and expert time, training, onboarding, software, infrastructure, overhead allocation, overtime, contingency, rejected work, rework and late-delivery penalties. Separate contracted, forecast, earned, invoiced, paid and outstanding amounts. Implement internal simulated approvals, adjustments, reversals, invoice PDFs and reconciliation. No real transfers.

Build a scenario editor for volume, complexity mix, hours, productivity, staffing, rates, acceptance, attrition, reviewer ratio, audit coverage, deadlines, training lag and contract value. Compare a baseline with at least three saved alternatives. Include a standalone $3M, 150,000 accepted tasks, 12-week exercise separate from Northstar.

Use a transparent capacity baseline, constrained workforce allocation via linear or mixed-integer optimization and at least 1,000 seeded Monte Carlo trials for the full run. Respect skill pools, ramp time, reviewer bottlenecks, budgets, shift limits and minimum audit coverage. Model rework explicitly and avoid counting rejects twice. Show P10/P50/P90 completion dates, probability of meeting the deadline, backlog, cash needs, margin, sensitivity and binding constraints. Explain infeasible scenarios. Compare with a naive forecast on a historical holdout.

Unit test a simple independent-attempt baseline. For 50,000 accepted tasks, 85% yield, 40 working days, 6 productive hours per day and 30 minutes per attempt, show 58,824 required attempts and 123 contributors before buffer. Applying 15% to the rounded headcount gives 142. State why this expected-volume estimate does not guarantee the deadline. A $1.5M contract with $1.125M total costs gives $375,000 profit and 25% margin.

### 11. Risk, incident and change management

Include live risk registers with probability, impact, severity, triggers, mitigation, owner and deadline. Implement incident declaration, containment, batch holds, investigative queries, root cause notes, response timelines, client communication drafts, corrective actions, verification and reopening. Seed an incident where a falling portfolio average is due to a changing task mix and another where within-domain quality really declines. Require evidence before claiming causality.

### 12. Dataset management and multilingual research

Support import, preview, schema mapping, quarantine, deduplication, versioning, lineage, coverage quotas, group-aware train/validation/test splits, integrity checks, export and rollback. Preserve original submissions and link every exported item to its accepted attempt, rubric, approvals and dataset version. Produce CSV, JSONL, Parquet and a package with README, dataset card, checksums, schema, release notes and rejection reasons. Prove a separate consumer can reload the package and verify it.

Include a language collection workspace with speaker registration, language and dialect, consent purpose and version, recording/upload, transcription, translation, intent, segment review, independent linguistic verification, adjudication, demographic coverage where consent permits, withdrawal and speaker-disjoint splits. Use synthetic fixtures and explicitly mark unverified samples. Provide an empty Ehugbo collection option for future contributors. Do not fabricate authentic Ehugbo speech, translations or native approval. Add a local intent-classification baseline with train/evaluate commands, optional speech recognition adapter, transcript comparison and error analysis. Demonstrate withdrawal blocking future export, flagging affected previous releases and initiating remediation. No real participant data in the seed.

### 13. Client portal

Restrict each client to authorized projects, approved milestones, requirements, status updates, release packages and feedback. Include acceptance, partial rejection, issues, deadlines and corrections. Hide private contributor details, compensation, internal risk scores, hidden answers and other clients. Test permissions on downloads, URL changes, search, counts and exports. A package must never silently change after sign-off.

### 14. AI operations assistant

Deliver an offline assistant with a tested intent router, scoped read-only analytic functions, evidence retrieval and templated summaries. Label this mode clearly. Add an optional language-model adapter for natural-language planning and explanation. Implement bounded multi-step investigations that can select a metric, compare periods, inspect slices, retrieve examples and draft an action. Support at least these questions.

- Which deliveries are likely to miss their deadline, and why?
- Why did first-pass yield decline last week?
- Which rubric version has the most overturned decisions?
- What changes if we add 12 reviewers?
- Which domains are below quota?
- Draft a client update for the current hold.

Show filters, timestamps, denominators, links to source rows and limitations. Validate numbers against trusted queries. Return insufficient evidence when appropriate. Treat documents and task text as untrusted data. Never run unrestricted SQL or shell commands from chat. Require explicit authorized confirmation for changes. Record actions and test access boundaries.

### 15. Audit logs and administration

Track actor, role, organization, action, resource, event time, correlation ID, reason and redacted before/after changes. Provide append-only application events, search, exports and timeline views. Restrict administrative actions, redact credentials, implement secure password handling with established libraries, session expiry, server-side tenant isolation, input validation, safe attachments, CSV formula safeguards, rate limits and backup recovery. Include a permission matrix for administrator, executive, project lead, operations manager, contributor, reviewer, expert, QA analyst, finance and client. Demo role selection must be local-only and disabled by default outside demo mode.

## 06 · Measurement contract and release decisions

Maintain a central metric registry shared by dashboards, API, assistant and reports. Document grain, numerator, denominator, filters, exclusions, incomplete periods, owner and SQL. Use weighted totals where appropriate. Show “insufficient data” for zero denominators. Never average percentages blindly. Keep historical snapshots reproducible.

- First-pass yield = distinct tasks accepted at first decision without rework / distinct tasks with a first decision. Report pending separately.
- Rework rate = distinct tasks returned at least once / distinct decided tasks in the cohort. Separate repeat correction events.
- AHT = total valid active handling minutes / completed attempts. Also report median and P90 by difficulty.
- Throughput = distinct newly accepted tasks per interval. Report gross submission volume separately.
- Client acceptance = distinct accepted release items / distinct client-decided items. Report outstanding items, resubmissions and reversals separately.
- Cost per accepted task = attributable cost including failed work / distinct accepted tasks for a matched scope. Margin = (recognized revenue − matched costs) / recognized revenue. Show forecast and actual simulated ledger values separately.
- Define gold accuracy, audit defect rate, escaped defects, review overturn rate, utilization, SLA compliance, coverage, duplicate rate, time to proficiency and backlog age with explicit eligibility and observation windows.

For Northstar, require 100% schema validity, no unresolved critical defects or prohibited identifiers, all contracted quotas satisfied for the release, no prohibited split overlap, valid rights, completed required reviews and a fresh independent audit. Use a predeclared simple random sample from the frozen release and a one-sided 95% Wilson lower bound of at least 98% for audited binary correctness. Use a census and exact observed fraction for small batches reviewed in full. Document sample size and assumptions before collecting decisions. Do not use a risk-selected sample for this gate. For stratified reporting, use appropriate design weights and uncertainty. Do not repeatedly resample unchanged failed batches until they pass. Material corrections create a new version requiring revalidation. Show failed criteria, affected IDs, remedy and authorized release decision. Verify that 500 of 500 correct passes and 480 of 500 fails under the stated sample rule.

## 07 · Interface standard

Design a polished, restrained desktop-first product for daily operations. Use a compact role-aware sidebar, project switcher, search, date scope, breadcrumbs, contextual actions and visible synthetic-data status. Use strong hierarchy, readable typography, consistent spacing, restrained navy and teal accents, semantic severity labels, accessible colors and tabular numerals. Prioritize a clear decision and next action on every screen. Avoid filler graphics, excessive cards and unexplained scores.

Support 1440×900, 1280×800, tablet and mobile layouts. Make charts keyboard accessible with underlying data tables and downloadable values. Provide visible focus, labels, keyboard navigation, meaningful empty states and accessible error messages. Include column selection, sticky table headers, search, pagination, filter reset and detail drawers. Verify layout with real browser screenshots and fix clipping, unreadable charts and broken controls. Use a clear offline or degraded-state indicator when optional integrations are unavailable.

## 08 · Build sequence and verification

Complete each milestone with a runnable product, regression tests and updated progress. Keep the primary workflow usable as scope grows.

| Stage | Build | Evidence required |
|---|---|---|
| 1 | Architecture, schema, authentication, seed fixtures, UI shell | Migrations from blank DB, role tests, first login |
| 2 | One end-to-end task, review, rework, audit, delivery and client decision | Browser test across roles, restart persistence, downloaded record |
| 3 | Full generator, client scoping, workforce, projects and dashboards | Population manifest, independent SQL reconciliations, saved filters |
| 4 | QA rules, anomaly models, calibration, disputes and incidents | Held-out report, leakage checks, incident recovery replay |
| 5 | Finance, optimization, forecasting and scenario comparison | Known-answer fixtures, ledger reconciliation, feasible and infeasible cases |
| 6 | Benchmark runner, multilingual collection, assistant and release tools | Scored traces, consent test, grounded responses, package round trip |
| 7 | Full-scale run, accessibility, performance, deployment and documentation | Clean-install log, measured timings, screenshots and acceptance matrix |

Use isolated test databases. Include unit, property or invariant, API integration, role isolation, browser, regression, statistical and performance checks. Verify duplicate requests, network retries, failed worker recovery, concurrent acceptance, stale approvals, invalid uploads, release rollback, repeated seeds and backdated events. Confirm that joining multiple reviews and payments does not multiply volume or costs. Compare key dashboard totals to independently written SQL across full history and at least three filtered slices. Test every visible primary action and capture browser errors. Verify exports by parsing the files.

Run both the quick demo and 500,000-attempt profile when feasible. Run the million-attempt stress configuration separately using bounded resources. Record hardware, software versions, seed, row counts, run times, memory, disk, query plans and failure rates. Target warm P95 below 500 ms for paginated lists and 2 seconds for dashboards with 10 concurrent local users over at least 100 requests per route. Report misses honestly and optimize measured bottlenecks. If constrained, checkpoint the full job, document the tested scale and provide a continuation command. Never extrapolate measurements as completed tests.

## 09 · Handover package

Deliver these actual artifacts in organized folders. Generate related reports from shared data so totals agree. Keep private demo credentials out of screenshots and source control.

- Engineering — source, lockfiles, migrations, seed scripts, sample exports, API reference, architecture and ER diagrams, environment configuration, CI checks, Docker setup, health checks, deployment instructions, access matrix, backup/restore runbook and troubleshooting.
- Project leadership — charter, business and technical requirements, statement of work, roadmap, acceptance matrix, RACI, staffing plan, editable financial model with formulas and scenario inputs, risk register, decision log, change request, sprint report, client status update, incident report, root cause analysis and retrospective. Populate with Northstar examples and named fictional owners, dates, alternatives and consequences.
- Quality and research — annotation handbook, gold examples, calibration exercise, audit plan, data dictionary, validation SQL, data cards, benchmark guide, experiment configurations, model cards, error analysis and limitations.
- Portfolio — concise README with setup and demo path, real screenshots of running software, five component case studies, a two-minute recruiter walkthrough, a ten-minute technical demonstration, an executive PDF, interview questions with evidence-based answers and résumé bullets explicitly describing the simulation. Link results to scripts, run IDs and artifacts. Explain a concrete quality–cost–deadline decision.
- Operations — local startup and shutdown, demo accounts by role, exact steps to reproduce Northstar, reset instructions, production-readiness gaps and an optional cloud deployment plan. Keep public deployment and external publication separate from local completion.

## 10 · Final response to the owner

Start with how to open Atlas, the verified local URL if running, and the shortest clean-start command. Provide links or paths to the repository, reports, screenshots, test results and demo guide. Summarize completed modules, actual generated counts, measured results, remaining constraints and disabled optional integrations. Include a requirement-by-requirement status table with passed, failed, blocked and unverified clearly distinguished. State what was simulated and what was measured. Give precise recovery commands for any genuine blocker.

Begin now by inspecting the workspace, recording the plan and implementing the first working workflow. Continue through delivery and verification. Do not stop after presenting a plan.
