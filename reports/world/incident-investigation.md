# Investigating two changes in first-pass yield

Synthetic data • Portfolio simulation

The source snapshot contains 500,000 attempts. This analysis compares the final observed first-pass outcome of tasks created in each UTC window.

The symmetric Kitagawa decomposition allocates the change in acceptance rate between changes in stratum proportions and changes in acceptance within each stratum. The calculation uses strata present in both comparison periods. Their weights sum to one separately within each period.

## Portfolio demand mix

The larger contribution to the observed decline came from a change in the mix of task strata.

| Creation window (UTC) | Start inclusive | End exclusive | Decided | First-pass accepted | Yield |
|---|---|---|---:|---:|---:|
| reference | 2026-08-26 | 2026-09-17 | 11,720 | 10,057 | 85.81% |
| alert | 2026-09-17 | 2026-10-09 | 18,704 | 15,824 | 84.60% |
| follow_up | 2026-10-09 | 2026-10-31 | 11,758 | 10,306 | 87.65% |

Stratifying by difficulty tier retained 100.0% of reference tasks and 100.0% of alert tasks. The common-support change was -1.21 percentage points, comprising -2.55 points from the mix and +1.34 points from within-stratum yields.

Task 472251 in project 1 contains a reviewer return on attempt 472251 and an approved correction on attempt 472252. The original was submitted 2026-10-30T13:38:00Z. The correction was submitted 2026-10-30T15:09:33Z.

Creation cohorts use the final observed state of each task. Windows and strata are predeclared. Decomposition is descriptive. Other shifts in demand, staffing or sources can affect the rates. Individual corrections show case recovery; they do not establish population recovery or cause.

## Northstar Juniper pilot

The larger contribution to the observed decline came from changing acceptance rates within comparable task strata.

| Creation window (UTC) | Start inclusive | End exclusive | Decided | First-pass accepted | Yield |
|---|---|---|---:|---:|---:|
| reference | 2026-10-24 | 2026-11-10 | 1,513 | 1,327 | 87.71% |
| alert | 2026-11-10 | 2026-11-28 | 1,809 | 1,184 | 65.45% |
| follow_up | 2026-11-28 | 2026-12-01 | 195 | 172 | 88.21% |

Stratifying by professional domain and difficulty tier retained 100.0% of reference tasks and 100.0% of alert tasks. The common-support change was -22.26 percentage points, comprising -0.31 points from the mix and -21.95 points from within-stratum yields.

Task 499811 in project 1 contains a reviewer return on attempt 499811 and an approved correction on attempt 499812. The original was submitted 2026-11-30T00:51:06Z. The correction was submitted 2026-11-30T01:40:36Z.

Creation cohorts use the final observed state of each task. Windows and strata are predeclared. Decomposition is descriptive. Other shifts in demand, staffing or sources can affect the rates. Individual corrections show case recovery; they do not establish population recovery or cause.

## Reproduce

Run the incident diagnostics script on the same signed profile. Its JSON records every matched stratum, both weights, the contribution terms, coverage, guideline counts, example task/attempt IDs and correction timestamps. The decomposition selects no hidden labels.
