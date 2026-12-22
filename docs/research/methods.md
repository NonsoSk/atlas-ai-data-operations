# Atlas research and planning guide

Synthetic data • Portfolio simulation

The case studies trace three decisions to inspectable outputs. Compare review policies on two versioned full populations, inspect the saved file from a failed SQL task, or follow a synthetic recording through consent and withdrawal. Each study includes a disposable reproduction command. [Quality prioritization](../case-studies/quality-prioritization.md) · [Agent evaluation](../case-studies/agent-evaluation.md) · [Language data](../case-studies/language-data.md)

The operating demo uses a 5,000-attempt generator v2 snapshot. The archived full and stress model cards under `reports/research/full` and `reports/research/stress` were trained against the 500,000- and 1,000,000-attempt v2 source populations. The separately signed v3 capacity-constrained history supplied the full chronological research experiment. Fresh full and stress namespaces now default to generator v5, which changes domain assignment, review selection, dates and payroll. Full v3 training and intent receipts belong to that source signature. Model performance figures and fitted artifacts apply to the population, partition and version recorded for their own experiment.

## Investigation and access

Sign in as a project lead and open **Operations assistant**. Choose a question, inspect the cutoff and denominators, and follow the source record. The router calls a finite set of parameterized, read-only queries. Questions and task descriptions cannot select a SQL statement, run a shell command or authorize a write. Client, contributor and reviewer sessions cannot enter the internal research API. Authorization of the project happens in the HTTP layer before analytics executes.

The first-pass comparison uses the same metric registry as the dashboard, two consecutive complete seven-day task-creation cohorts, and outcomes observed by the demo clock. Very small cohort denominators can produce large changes. A low rate in one cohort justifies inspecting examples. It does not on its own establish a cause. The client update is an unsent draft. Deadline warnings use milestone dates and dependency states.

## Quality triage and calibration

In **Quality assurance**, queue model training, inspect the routing queue, and open an attempt. An authorized analyst can record a false positive, appeal, override or confirmation with evidence. All score bands are editable. A current unresolved critical failure or hard contract failure takes precedence. Neither model scores nor timing alone can authorize a worker restriction or release. The QA scan examines up to 250 recent project attempts. It records versioned findings, supports repeated runs and routes investigators to the affected records. Image checks compare bounded uploaded images with a horizontal difference hash. Text similarity uses offline character TF-IDF, and shared-source groups identify cross-split leakage.

The training command reads the separately protected evaluation database. Serving endpoints never open it. The feature allowlist contains only submission-time observations. Timing, tool latency and answer length can reflect task difficulty. Model evaluation excludes labels, generator flags, identities, outcomes, incident IDs and future timestamps from the input matrix. Deduplicated task groups are allocated to train, validation or test. Separate withheld contributor and template groups are completely absent from development. A task intersecting either challenge group also stays out of development. Challenge slices can overlap each other and must not be added together.

Train-only preprocessing fits a logistic regression and an Isolation Forest. The rule baseline uses missing evidence, absent tool identifiers and possible prohibited identifiers. The validation split selects thresholds by F1. The untouched test set supplies confusion matrices, precision, recall, ROC-AUC, PR-AUC, calibration and task-cluster bootstrap intervals. The equal-budget comparison ranks the same cases under four policies with seeded independent tie breaks. False positives consume exactly one review slot each. The estimated number of reviews per detected defect is a modeled allocation consequence. Actual elapsed training time has a separate field. Raw Isolation Forest percentiles and rule scores are review priorities. They carry no calibrated probability interpretation.

For larger populations, a deterministic hash of task ID samples approximately 40,000 attempts. Sample sizes, groups and denominator counts are recorded. The operational independent sample is a separate five-percent simple random sample of the scored frame. Northstar release acceptance always uses its own frozen release and audit.

**Adjudication** computes raw observed agreement, Cohen's kappa on a fixed reviewer pair, and nominal Krippendorff's alpha on pairable units with missing values. Degenerate denominators give an unavailable result. The paired calibration lesson uses 100 scripted cases with class imbalance. Its baseline has 96% raw agreement and negative kappa. Changes in that exercise illustrate a statistical effect and do not measure real reviewer improvement.

## Capacity and economics

The linear program allocates ordinary attempts to generalists or specialists and complex attempts to specialists, subject to a contracted complexity mix, hours, reviewer and independent audit time, training lag, attrition and spending limits. Scenarios are conditional on editable staffing and rates. Fixed and training costs accrue before production. Piece bonuses and hourly labor enter marginal cost. Overtime uses 1.5 times base pay, with overhead and late penalties separately specified. Cash need assumes every simulated cost is funded before collection. Forecast recognized revenue is proportional to accepted volume up to the contract ceiling. The operational ledger owns actual simulated accruals and recognition.

The seeded trials sample contributor productivity, reviewer productivity, shared attendance and acceptance yield. Each failed attempt consumes one unit of capacity. Target volume is capped once. Completion dates extrapolate the realized rate over business days, subject to funding. Unfunded completion has no date. Calendar holidays are omitted from projected completion dates. The paired holdout compares fixed-origin weekday and trailing-average calendar-day forecasts of first human acceptance. Its forecast target differs from the staffing model's counterfactual target.

The editable workbook calculates deterministic expected-volume capacity and margin. Its margin excludes stochastic lateness. Choose a case on **Forecast** and edit the amber inputs on **Assumptions**. The application provides the Monte Carlo outcomes for each plan, including the independent $3 million, 150,000-task exercise.

For the independent-attempt example, 50,000 divided by 0.85 and rounded upward gives 58,824 attempts. At 30 minutes per attempt, 40 six-hour working days provide capacity for 480 attempts per contributor. Round 58,824 divided by 480 upward to 123 contributors, then multiply that rounded count by 1.15 and round upward to 142. The expectation offers no guaranteed completion date. A $1.5 million contract less $1.125 million in costs yields $375,000 profit and a 25% margin.

## Office agent benchmark

Every case is reproducible from its numeric ID. The suite combines ten domains, five operation families per domain and twenty parameter variations per family. Development, validation and test split on whole families. The 1,000 unique parameterizations use 50 domain-operation templates and five shared mathematical operators. This tests narrow, bounded office tasks, with no commercial agent evaluation.

Cases carry visible inputs, eligibility conditions, unit, source, tool allowlist, human criteria, critical failures and reference values. Agents can read case-local documents, an HTML queue, read-only SQLite rows or structured data. They save a formula workbook, cited memo, JSON policy or schedule, HTML selection, CSV analysis or SQL result. Graders reopen the saved artifact, recompute the expected value, compare source IDs and check the action sequence. Excel grading validates source cells and the exact permitted formula. It does not depend on an external Excel calculation service. The shortcut baseline sometimes ignores archived rows or gives up after a recoverable error. The careful agent filters and retries.

The archive contains input artifacts, a synthetic local website page, a separate SQLite reference database, case contracts, all traces and saved outputs. Use a read-only database URI to inspect the SQL cases. Both baselines run locally. Trajectories record visible steps and scrubbed arguments. Cost is modeled as one cent per local tool attempt. Latency is directly measured by a monotonic clock. Confidence intervals resample entire families. Human disagreement is explicitly unavailable until an authorized independent human rating is collected. A separate evaluator can request a blinded trace, inspect only the observed actions and sources, and submit one evidence-backed pass or fail. Atlas rejects self-rating and repeated ratings. The benchmark panel counts disagreements among recorded project ratings. The provider adapter is tested separately with a bounded mock. No external model was called.

## Language and optional adapters

The English intent baseline trains on 30 invented speakers, validates on six and tests on a different six across four task intents. All utterances use scripted patterns. The archived intent card repeated every test string in training. Current training enforces disjoint speaker IDs and normalized utterances and uses separate held-out phrase banks. The score measures recognition of scripted English. It supports no conclusion about natural speech or Ehugbo. The participant collection and withdrawal system is separate. Unverified participant material never enters the prototype training corpus. The local speech adapter accepts a configured callable with bounded audio bytes; no recognizer is enabled in the demo.

Run from the repository root with the configured Python interpreter.

```text
python atlasctl.py train
python atlasctl.py benchmark
python atlasctl.py simulate
python -m atlas.research replay --case 201 --agent careful
python -m atlas.research train-intent
python -m atlas.research evaluate-intent
python -m atlas.research compare-transcripts "track my order" "track my parcel"
python -m pytest -q tests/test_research.py
```

Provider calls require an explicitly configured HTTPS planning gateway. Its host, URL, bearer credential and cost limits come only from operator environment variables. The gateway must enforce the per-call maximum. The local adapter accepts bounded plans and reported cost, stops on a budget violation, and supports cancellation before subsequent calls. The demo CLI requires a separate opt-in flag on every external invocation. Plans from a provider cannot execute tools or mutate records. The offline baseline has no network or credential requirement.

## Evidence

The `reports/research` folder contains the demo model card, intent card, benchmark scorecard and replay archive, scenario trial summaries, editable workbook and independent workbook verification. The `full` and `stress` subdirectories hold measured model cards at their respective population sizes when those commands have actually run. Trained binary model objects and instructor-only error examples live inside the local ignored data namespace. To recreate publications on an isolated seeded database, use the normal CLI commands above. Each run appends a research run ID and preserves previous planning assumptions.

## Precise source annotations

An eligible reviewer opens a submitted attempt in **Independent review**. The evidence editor recovers an unsent draft in the same browser tab and saves the annotation to the authenticated workspace. Text spans use Unicode code-point offsets, audio and screen segments use milliseconds, and image regions use normalized left, top, right and bottom coordinates. Reviewers can drag a box or enter numeric bounds by keyboard. Pairwise responses have a deterministic shuffled presentation for each reviewer and attempt. Recorded preferences preserve the chosen candidate and displayed order. The support rubric records a versioned reference, a 0–2 evidence anchor, confidence and rationale. A reviewer can abstain or submit an evidence-backed escalation to an independent expert. The source and earlier reviewer decisions are preserved.

Run `python scripts/verify_annotations.py` with the built web client, a local Chrome browser or installed Playwright Chromium, and permission to open a temporary loopback port. It seeds disposable records, exercises the browser and checks the submitted references directly in SQLite.

## Canonical chronological QA run

To reproduce this historical experiment under a fresh name, first seed a full namespace explicitly with `--generator-version 3`, then train with `python3 atlasctl.py train --name NAME --output YOUR_OUTPUT`. The version 3 data card pins the signed baseline checksum. Its 38,625 systematically sampled labeled attempts include 6,166 in the final test partition. With 925 slots each, Isolation Forest found 302 simulated defects, logistic regression found 292, the rules found 270, and random scheduling found 109. These are observed outcomes against private synthetic labels. The earlier v2 experiment is independently reproducible from its own signed source. [V3 model card](../../reports/research/chronological-full/model-card.json) · [V2 model card](../../reports/research/full/model-card.json)


## Independent audit and version history

The [independent validation report](../../ML_VALIDATION_REPORT.md) includes five seeded fits, a strictly future holdout, feature ablations, original and corrected scores, archive regrading and local language-consent experiments. Quality 1.2 identifies synthetic feature dependence and reports ordinal priority bins. Office Suite 2.0 adds a required domain decision to each case. Replays and blind ratings follow the scoring contract saved with their run. Earlier unversioned case traces are interpreted using the original Office Suite 1.0 and report an unrecorded grader version. Starting an existing demo adds versioned results without rewriting the prior reports, estimators or replay bundle. Use the evaluation selectors to inspect older runs.

Client delivery and transferable snapshots require affirmative permission tied to the recorded purpose and consent version. The default is internal use. Legacy releases with language material and no explicit pinned grant require a new consented release. Future participant registration requires a project lead or administrator to document an independent verifier’s language and dialect qualification before the verifier or adjudicator can approve. No qualified native Ehugbo speaker is seeded.

## Published replay archives

Both published replay ZIPs contain the synthetic order table as `reference/orders.csv`. The table has 695 rows across 100 SQL cases. Each original case contract, trajectory, source input and saved result is preserved byte-for-byte. The independent replay check loads the CSV into an in-memory, query-only SQLite connection. Newly generated local benchmark bundles keep their native SQLite reference. The reader supports both formats.

The archived receipts identify the original ZIP bytes. To compare an original digest, reconstruct that packaging in a temporary directory. The two ZIPs restored from the published CSVs matched the complete historical files byte-for-byte in the publication check.

```sh
run=$(mktemp -d)
python3 scripts/replay_reference.py reports/research/benchmark-replays.zip "$run/original.zip"
python3 scripts/replay_reference.py evidence/independent/research/post-fix/suite/benchmark-replays.zip "$run/corrected.zip"
python3 -m zipfile -t "$run/original.zip"
python3 -m zipfile -t "$run/corrected.zip"
```

| Replay suite | Published ZIP SHA-256 | Reconstructed ZIP SHA-256 |
|---|---|---|
| [Original suite](../../reports/research/benchmark-replays.zip) | `fa9c3811fe68a3476c3cea9da322072dd5a2e88dd7f00969c3961f12fcdedd90` | `5716a7c1931e276c1f9b44328835741aaf9a54620e20b888dd0527b2830f7680` |
| [Corrected suite](../../evidence/independent/research/post-fix/suite/benchmark-replays.zip) | `bf29703496796d7345de59924d6e6e14ff3aecd57bab371c2ae2f8c2c5b61de2` | `51d4dc4663038498da91e3c5dcdfeb8939f567df7d4d33dcf069457010e61b94` |
