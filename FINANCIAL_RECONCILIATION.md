# Independent financial and workforce reconciliation

**Synthetic data • Portfolio simulation**

The original full seed-42 v3 dashboard showed 8,608 Northstar tasks awaiting a decision. Independent reconstruction found 6,212. Across 30 projects the dashboard counted 39,097 tasks returned, although 36,130 had a resolved return. A repeated expense request could double an approved cost. The four standard deterministic workbook cases did reconcile. Invalid inputs and a valid zero-cost scenario did not.

The corrected implementation was exercised against the same signed historical population and against new transactions on disposable database copies. The 7 dashboard slices now reconcile on all 189 measure values and their underlying components. All 30 portfolio project rows and weighted totals reconcile. Eleven simulation cases reconcile with the independent trial calculation. All 63 formulas in the revised workbook reconcile in each of 51 actual LibreOffice recalculations.

## Scope and method

- The before/after comparison source was v3, seed 42, cutoff 2026-12-01 00:00 UTC, manifest `85281fcca4610aca017ab15d64b21e610a9850c306d6fd29e854b3564e8ce445`. This preserves the same input population before and after application changes. A separate fresh v5 census below uses its own signed source. [Original measurements](evidence/independent/finance/dashboard-before.json) · [Current measurements](evidence/independent/finance/post/dashboard.json)
- The expected side reads base tables and groups Python collections at task, attempt, reviewer, delivery, worker, contract, ledger and audit-item grain. Application services supply the observed side. Seven Northstar filters covered the full project, one domain, cohort/language, a guideline version with dates, client, risk and an empty cohort. The 27 measures include handling, volume, backlog, repeat returns, client decisions, audit and gold accuracy, SLA, utilization, training, contract coverage and finance. The test compares unrounded component sums before checking presented ratios. [Dashboard reconstruction](scripts/independent/finance_dashboard.py)
- Independent event-time counts, weekday contract allocations, status counts, previous-period and current-period totals reconcile in 21 windows across three, six and twelve months. One cutoff is October 7. Prior-period totals cover full prior calendar months even when the comparison month is partial. Current-state breakdowns cover work created by cutoff. They do not reconstruct the past status of each work item. Eighteen observed difficulty/selection groups reconciled on count, median and P90. [Period checks](evidence/independent/finance/post/dashboard.json) · [Cohort groups, open-incident IDs and creation months](evidence/independent/finance/post/dashboard-dimensions.json)
- Disposable, authenticated operating workflows exercised submission, review, adjudication, client rejection, expense authorization, reversal, invoice and payment. The independent holdout and forecasts use fresh calculations. The LP oracle uses closed-form contributor, specialist, reviewer and budget limits. The simulation oracle reuses the declared random seed and distributions, then computes each of 1,500 trial outcomes individually. Matching the simulation confirms its implementation under its assumptions. It provides no empirical validation of its synthetic distributions. [Transaction and model checks](scripts/independent/finance_transactions.py) · [Calendar checks](scripts/independent/workforce_calendar.py)
- The original workbook is archived byte-for-byte. The default workbook has four named cases. Copies had caches cleared and inputs changed for independent native recalculation. Reference values were derived from person-hours, workload, wages and cash constraints in Python. Excel desktop itself was unavailable. [Original workbook](evidence/independent/finance/original-financial-model.xlsx) · [Independent workbook harness](scripts/independent/finance_workbook.py) · [Updated workbook](reports/research/northstar-financial-model.xlsx)

## Preserved v3 source reconciliation

| Population or measure | Independently observed |
|---|---:|
| Northstar accepted work items | 11,037 |
| Northstar first-pass acceptances / substantive decisions | 10,744 / 12,593 (85.32%) |
| Northstar resolved returns / substantive decisions | 1,724 / 12,593 (13.69%) |
| Northstar earned revenue / attributable cost | $238,560.00 / $277,162.85 |
| Northstar profit / earned margin | −$38,602.85 / −16.18% |
| Northstar attributable cost per currently accepted task | $25.11 |
| All projects, earned revenue / incurred costs | $4,642,459.50 / $5,841,873.28 |
| Worker payments allocated to their original payees | 100,000 payments / 106,244 unique source lines / $1,006,026.56 |
| Isolated invoice | 100 lines / $3,000.00 invoiced / $3,000.00 collected |
| Duplicate settlement | HTTP-equivalent 409, no second receipt |
| Required volume / base staff / buffered staff | 58,824 attempts / 123 contributors / 142 contributors |
| Deterministic workbook accepted volume | Baseline 35,882 · overtime 44,853 · 12 more reviewers 50,000 · ten-day extension 45,084 |

The baseline includes no independently audited release items. Accuracy has an empty denominator there. A separately frozen and independently audited release exercised the populated path. Amounts are simulated USD. Project targets and contract values remain whole-project figures under task filters. Portfolio yield is a ratio of summed counts. Modeled cash need is forecast total cost under the workbook's cost assumptions. The forecast does not simulate collection lags or a daily cash balance.

## Current v5 full population

The seven dashboard scopes were rerun on the full seed-42 v5 operating database with native source signature `16456981245669de3c73dc601c6e4bcad513deafe3921581c2421d7a7204a7f4`. All 189 values and numerator/denominator pairs matched the independently derived populations, including 40 critical-risk tasks and an empty cohort. All 21 event-time comparisons and 30 project portfolio rows also matched. [Current complete dashboard reconciliation](evidence/independent/finance/post/dashboard-v5.json)

| v5 measure | Source result |
|---|---:|
| Portfolio accepted / contracted | 260,383 / 438,748 |
| Northstar earned / incurred / margin | $298,290.00 / $341,891.62 / −14.62% |
| Portfolio revenue / incurred cost | $4,651,352.00 / $5,900,892.65 |
| Contributor labor / reviewer labor | $4,778,596.40 / $1,122,296.25 |
| Repriced contributor / reviewer / revenue rows | 500,000 / 350,000 / 187,619 |
| Line-level amount discrepancies | 0 / 1,037,619 |
| Worker settlement allocations | $5,854,053.09 |

The receipt fingerprints ordered ledger IDs, source keys, task/attempt IDs, posting times, amounts and project identities. For example, ledger 17 records 377 cents for independent review of attempt 2 and ledger 19 records 2,450 cents for the separately accepted delivery of task 2. Those rows agree with the effective reviewer rate and the distinct client contract. The digest of the complete line-identity sequence is `37b8e73e76e7b4631c736773571817ec66f847f2c9b289d573ef0b4519b0e393`. Worker settlement allocation totals differ from all accrued labor because open accruals have not all been paid. [Line-level finance census](evidence/independent/finance/post/ledger-census-v5.json) · [Independent full-world repricing and settlement](evidence/independent/data/post/revision5-full-rates-and-sources.json) · [v5 holdout and scenarios](evidence/independent/finance/post/v5/transactions.json)

## Findings

### FIN-01 · High · Pending population included automated returns

- **Description** The pending measure selected any attempted task without a substantive review. It included tasks the system had already routed to rework.
- **Evidence** Project 1 reported 8,608. Independent source status and vote checks counted 6,212 waiting and 2,396 already in rework. [Before](evidence/independent/finance/dashboard-before.json) · [After](evidence/independent/finance/post/dashboard.json)
- **Affected files** [Metric registry and query](atlas/metrics.py)
- **Business impact** A lead could overstaff the review queue and leave failed submissions waiting for contributors.
- **Reproduction procedure** Run the dashboard reconciliation on v3 seed 42 and inspect `metrics.pending` in the unfiltered slice.
- **Recommended correction** Require a submitted work state and no substantive decision in the reported pending population. Applied and verified.

### FIN-02 · High · Dissent overstated rework and later client feedback rewrote first-pass yield

- **Description** A return vote counted as rework while its adjudication remained open. A later client rejection removed the original internal first-pass acceptance.
- **Evidence** 2,967 excess returns across 30 projects. In the isolated case a single dissent lifted the original numerator from 32 to 33 even after expert acceptance. A separate first-pass numerator rose from 137 to 138 then fell to 137 on client rejection. [Original decisions](evidence/independent/finance/transactions-before.json) · [Corrected decisions](evidence/independent/finance/post/transactions.json)
- **Affected files** [Governed metrics](atlas/metrics.py) · [Repeat corrections](atlas/extended_metrics.py) · [Performance reconciliation](scripts/world_performance.py)
- **Business impact** The metrics could wrongly penalize a contributor after a client's separate delivery decision or exaggerate rework demand.
- **Reproduction procedure** Submit a two-review task, record opposing votes then obtain expert acceptance. Independently return a first-pass task in client feedback.
- **Recommended correction** Count a resolved return and retain a first submission's independent internal outcome across subsequent task-state changes. Applied and verified.

### FIN-03 · High · Live labor postings bypassed contracted compensation

- **Description** Submission posted a flat 50 cents per minute. Each live review posted 350 cents. Expert adjudication and independent release audit had no labor postings.
- **Evidence** A contributor contracted at $34.72/hour submitted 30 minutes. The original ledger accrued $15.00. The corrected ledger accrues $17.36. Isolated tests also verify nonzero adjudication and audit costs. [Original](evidence/independent/finance/transactions-before.json) · [Corrected](evidence/independent/finance/post/transactions.json) · [Regression](tests/test_independent_finance.py)
- **Affected files** [Workflows](atlas/workflows.py) · [Release audit](atlas/releases.py) · [Labor posting](atlas/labor.py)
- **Business impact** Live worker pay and project margin could differ from contractual terms, even when historical payments reconciled.
- **Reproduction procedure** Enroll or select an hourly worker with a dated rate, submit 30 minutes, and compare the handling posting with the rate effective at submission. Trace a dispute and frozen audit to their respective cost rows.
- **Recommended correction** Apply effective-dated hourly or per-task terms. Live review and independent audit use modeled minutes of four plus task difficulty. Expert adjudication uses twice that duration. Staff without a reviewer pay agreement use the disclosed scenario reviewer wage. Contributor handling uses entered minutes. Applied to new activity.

### FIN-04 · High · A retry could create a second expense

- **Description** An authenticated expense request with the same actor, request key and contents created a new row on each retry.
- **Evidence** Identical requests returned IDs 1 and 2. Approving both posted 5,462 cents for one 2,731-cent expense. The corrected replay returned ID 1 twice and posted 2,731 cents once. Reversal restored the balance. [Before](evidence/independent/finance/transactions-before.json) · [After](evidence/independent/finance/post/transactions.json)
- **Affected files** [Finance transactions](atlas/finance_tools.py) · [Finance form](web/src/Finance.tsx)
- **Business impact** A lost HTTP response could double expenses after independent approval.
- **Reproduction procedure** Submit the same keyed expense twice and authorize every returned request ID.
- **Recommended correction** Store the request signature and result atomically with the financial mutation. Reuse the key on a browser retry. Reject changed input at the same key. Applied and verified.

### FIN-05 · Medium · Future postings appeared in current-period balances

- **Description** Current dashboard and billing queries lacked an economic-clock bound on ledger entries and reversals.
- **Evidence** A dated 2030 posting changed the 2026-12-01 cost balance by $135.79. The corrected balance remains constant. [Before](evidence/independent/finance/transactions-before.json) · [After](evidence/independent/finance/post/transactions.json)
- **Affected files** [Dashboard](atlas/metrics.py) · [Drill-through](atlas/dashboard_evidence.py) · [Billing](atlas/finance_tools.py)
- **Business impact** Forecast-period entries could affect actual margin, billable amounts and cost-per-accepted-task too early.
- **Reproduction procedure** On an isolated copy, insert the future-dated ledger row described in the transaction harness. Read the current balance before and after the insert.
- **Recommended correction** Apply the authoritative clock to postings, reversals, available invoice lines and collections. Applied.

### FIN-06 · High · Allocation ignored local working hours before a deadline

- **Description** Allocation divided queue minutes by weekly capacity and assumed work could begin at the instant of assignment.
- **Evidence** A contributor available for 20 hours/week in UTC was selected for a task due at 02:00 on the day of hire, seven hours before the first local opening. Before status was 200. After status was 409. [Counterexample](evidence/independent/finance/workforce-before.json) · [Retest](evidence/independent/finance/post/workforce.json)
- **Affected files** [Workforce allocator](atlas/project_flows.py) · [Shared shift placement](atlas/shift_replay.py)
- **Business impact** Leads could commit work to a worker who could not start before the client deadline.
- **Reproduction procedure** Run the workforce calendar harness. It creates a unique language/domain candidate, qualifies the candidate, and requests the early allocation.
- **Recommended correction** Place each queued task and proposed task on actual eligible local shifts, respecting employment, weekly absences, holiday dates, project availability overrides and existing workload. Applied.

### FIN-07 · Medium · Zero variable cost discarded funded labor capacity

- **Description** A valid zero wage and bonus configuration retained physical LP capacity but set the simulation's cash-limited attempt volume to zero.
- **Evidence** At seed 42 and 1,500 draws, independent accepted volume was 35,849. Original simulation returned zero. The corrected model returns 35,849. [Before](evidence/independent/finance/transactions-before.json) · [After](evidence/independent/finance/post/transactions.json)
- **Affected files** [Simulation](atlas/research/planning.py) · [Financial workbook authoring](scripts/build-financial-model.mjs)
- **Business impact** Finance could reject a physically feasible donated or fully prepaid labor scenario.
- **Reproduction procedure** Set both variable labor rates, piece bonus, fixed overhead and penalties to zero. Run the seeded forecast.
- **Recommended correction** Treat zero marginal cost as an unbounded cash constraint when startup is funded. Retain all physical constraints. Applied in simulation and workbook.

### FIN-08 · Medium · Forecast holdout used a provisional positive vote

- **Description** The holdout target took the earliest accepting review, including votes on tasks later disputed or returned. The production series could also remove a prior expert acceptance after a subsequent appeal returned the work.
- **Evidence** Project 2 weekday/flat MAE was 60.7857/52.3214 under the old labels and 59.7321/51.9643 under resolved acceptances. Both used the October 27 origin and a 28-day test. Northstar itself has only 26 eligible days and returns insufficient data. [Before](evidence/independent/finance/transactions-before.json) · [After](evidence/independent/finance/post/transactions.json) · [Frozen-period appeal before](evidence/independent/finance/appeal-clock-before.json) · [After appeal retest](evidence/independent/finance/post/appeal-clock.json)
- **Affected files** [Holdout target](atlas/research/planning.py) · [First accepted production events](atlas/insights.py)
- **Business impact** Forecast error was measured against an outcome different from the delivery series.
- **Reproduction procedure** Derive one resolved success per distinct task, aggregate by UTC date, freeze the origin and replay both forecasts.
- **Recommended correction** Use the same authorized acceptance definition as the production series and retain the original insufficient-data guard. Applied. On this holdout the simple flat model still has the lower error.

### FIN-09 · High · Spreadsheet accepted impossible inputs or returned cell errors

- **Description** A required blank contract was interpreted as zero. Training longer than the plan produced negative volume. Zero denominators and invalid scenario selections propagated spreadsheet errors.
- **Evidence** The original four standard cases matched the independent 54-cell calculation. The oversized training case produced −7,862 tasks. Invalid choices produced value errors. A valid zero-variable-cost case produced division errors. The revised workbook's 63 formulas × 51 cases all match (3,213 comparisons, including one perturbation of every editable numeric driver), with zero cell errors. [Original native results](evidence/independent/finance/workbook-before.json) · [Corrected native results](evidence/independent/finance/post/workbook.json)
- **Affected files** [Workbook](reports/research/northstar-financial-model.xlsx) · [Builder](scripts/build-financial-model.mjs)
- **Business impact** A staffing proposal could display negative accepted volume or unusable budgets without a clear correction path.
- **Reproduction procedure** Run the workbook harness with the included financial model. It writes perturbed copies to a temporary directory and independently recalculates all sheets.
- **Recommended correction** Validate the selected scenario and shared numeric assumptions. Display an input-status message and suppress dependent forecasts on invalid entries. Preserve genuine zero values and inactive blank scenarios. Applied.

### FIN-10 · Low · Signed history used floating-point rounding at half cents

- **Description** A small number of hourly contributor costs rounded on the opposite side of an exact nearest-even tie when represented with binary floats.
- **Evidence** The independent price census covered all 500,000 contributor, 350,000 review and 187,703 earned-revenue rows. In v3, 79 contributor lines differed by exactly one cent. They totaled $4,726,661.86, versus $4,726,661.97 when the entire contributor population was repriced. The net difference was $0.11. Every review and revenue amount agreed. The separate world audit observed 88 such rows ($0.20 net) in its v4 candidate. [Complete v3 pricing census and examples](evidence/independent/finance/signed-v3-ledger.json)
- **Affected files** [Schedule and pricing generator](atlas/chronological_world.py) · [Live labor pricing](atlas/labor.py) · [Independent repricing](scripts/independent/ledger_census.py)
- **Business impact** Historical source sums, actual recorded payments, invoices and reported totals reconcile to the cent with the signed books. Repricing borderline entries using precise contract arithmetic can differ by one cent per affected line.
- **Reproduction procedure** Reprice every booked attempt and review by effective wage and service date. Apply the dated 20% contributor premium and contract unit revenue. Compare exact decimal nearest-even rounded cents with each originally recorded line.
- **Recommended correction** Preserve immutable signed history. Version the generator with precise currency arithmetic for new worlds and use exact rounding for new live labor postings. The full signed v5 census has zero discrepancies across all 850,000 labor postings and all 187,619 revenue postings. [Closed v5 evidence](evidence/independent/finance/post/ledger-census-v5.json)

### FIN-11 · Medium · Later client decisions erased earlier delivery opportunities from the headline rate

- **Description** The original acceptance numerator and denominator retained one final decision per task. Each published client-decided release item, including a correction, is an independent opportunity under the contract. The separate outstanding count also kept only the newest delivery per task.
- **Evidence** A client returned a published item, then accepted the corrected version after a new submission, human review, independent audit and publication. The previous registry reported 1/1 (100%). Source IDs identify two distinct release items and support 1/2 (50%). With a compact accepted historical delivery, the correct result becomes 2/3 (66.67%). Two simultaneously pending deliveries now count as two outstanding items. [Original before/after-decision sequence](evidence/independent/finance/client-item-grain-before.json) · [Corrected sequence and item IDs](evidence/independent/finance/post/client-item-grain.json)
- **Affected files** [Delivery population](atlas/delivery_metrics.py) · [Headline ratio](atlas/metrics.py) · [Outstanding, resubmissions and reversals](atlas/extended_metrics.py) · [Metric definitions](docs/research/metric-definitions.md)
- **Business impact** A successful correction previously masked the rejected earlier delivery and could inflate acceptance to 100% while understating the unresolved client workload.
- **Reproduction procedure** Run the authenticated two-release fixture. It reads original and corrected release items independently from the compact historical source, compares source counts with all four API metrics at each stage and preserves item, attempt and release IDs. [Independent test and SQL](scripts/independent/client_acceptance.py)
- **Recommended correction** Count distinct published release-item identities at decision time. Exclude pending items from the denominator and preserve superseded decisions. Count outstanding eligible items, additional deliveries and switches between decided outcomes separately. Per-task billing remains once per accepted task. Applied and verified against the operating workflow and both full populations.

## Reproduction

Run from the repository root with the project Python environment. Financial and workforce counterfactuals use temporary database copies. Full v3 comparison requires a local v3 full seed-42 namespace. The workbook harness needs LibreOffice's `soffice` and Python's `openpyxl`. All routines use local synthetic data.

```bash
.venv/bin/python scripts/independent/finance_dashboard.py --db data/full/atlas.sqlite
.venv/bin/python scripts/independent/finance_transactions.py
.venv/bin/python scripts/independent/workforce_calendar.py
.venv/bin/python scripts/independent/finance_workbook.py
.venv/bin/python scripts/independent/client_acceptance.py --output evidence/independent/finance/post/client-item-grain.json
.venv/bin/python scripts/independent/ledger_census.py --db data/full/atlas.sqlite
.venv/bin/python scripts/independent/finance_dashboard.py --db data/independent-full-v5/atlas.sqlite --output evidence/independent/finance/post/dashboard-v5.json
.venv/bin/python scripts/independent/ledger_census.py --db data/independent-full-v5/atlas.sqlite --output evidence/independent/finance/post/ledger-census-v5.json
.venv/bin/python -m pytest -q tests/test_independent_finance.py tests/test_finance.py tests/test_world.py::test_dashboard_yield_requires_completed_first_pass tests/test_ops_workflows.py::test_qualification_appeal_schedule_and_allocation tests/test_period.py tests/test_extended_metrics.py
```

The finance, delivery-grain, period and dashboard regressions passed. The authorized three-page invoice PDF was independently parsed. All 100 line IDs are distinct and their printed amounts sum to the printed $3,000.00 total, invoice face and settled receipt. [Invoice PDF](evidence/independent/finance/post/invoice.pdf) · [Extracted line readback](evidence/independent/finance/post/invoice-readback.json) · [Regression test output](evidence/independent/finance/post/regression.xml)
