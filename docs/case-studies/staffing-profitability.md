# Staffing and profitability | How many reviewers would make the deadline credible?

Northstar wants 50,000 accepted tasks in 40 working days. With 148 contributors and 27 reviewers, should a project lead buy overtime, add reviewers or ask the client for more time?

I would start with the review queue. At the workbook's baseline rates, contributors can handle 72,150 attempts, while reviewers can clear 42,215. At 85% yield, that review capacity produces **35,882 accepted tasks**, leaving a gap of **14,118**. One training day, six-hour shifts, 4% attrition, 24 minutes for a simple attempt and eight minutes per review are shared assumptions. The model allows another 10% of review time for independent audits. [Workbook inputs and calculations](../../reports/research/northstar-financial-model.xlsx) · [Recalculated scenarios](../assets/evidence/staffing-scenarios.json)

## Compare four ways to staff the work

The workbook allocates capacity and applies the expected yield. It caps accepted work at the contract target. Revenue is $30 per accepted task up to $1.5 million. Planned cost includes fixed overhead, training, production labor and piece bonuses against a $1.45 million budget.

| Deterministic workbook scenario | Accepted tasks | Gap | Modeled cost | Modeled profit |
|---|---:|---:|---:|---:|
| 27 reviewers, 40 days | 35,882 | 14,118 | $804,190 | $272,270 |
| 27 reviewers, 1.5 overtime hours/day | 44,853 | 5,147 | $1,080,445 | $265,145 |
| 39 reviewers, 40 days | 50,000 | 0 | $1,098,409 | $401,591 |
| 27 reviewers, 50 days | 45,084 | 4,916 | $994,353 | $358,167 |

Overtime adds 8,971 accepted tasks to the baseline but reduces projected profit by roughly $7,126. The extra-reviewer plan is the only standard workbook case to meet the volume target on the original date. These figures describe an entire hypothetical engagement. The [Northstar transaction ledger](northstar-delivery.md) measures the accrued result for one project snapshot.

## Where would the plan break?

Recalculating the same workbook at **37 reviewers** gave 49,173 tasks. At **38 and 39 reviewers**, both plans reached 50,000. The 39th reviewer adds headroom. At 39 reviewers, 42 specialists constrain production at 60,804 attempts. Reducing yield from 85% to 80% lowers the forecast to **48,643**. Keeping yield at 85% but raising the complex share from 22% to 25% gives **45,481**. Complex tasks take 1.8 times as long as simple ones and require specialist time. [Inputs changed and individual capacity limits](../assets/evidence/staffing-scenarios.json)

![Finance and planning showing the four simulated scenarios and their deadline probabilities](../assets/staffing-scenarios.webp)

The application separately simulates shared variation in attendance, productivity, review speed and yield. At seed 42, the 39-reviewer plan reached 50,000 by the deadline in **640 of 1,500 trials (42.7%)**, averaging 48,029 accepted tasks. Baseline met the target in 0 trials, overtime in 142 and the extension in 160. I would discuss specialist cover and a smaller initial delivery with the client before committing to the date. These probabilities depend on synthetic distributions. [Simulation implementation](../../atlas/research/planning.py) · [Scenario receipt](../assets/evidence/staffing-scenarios.json)

## Reproduce the forecast

From an initialized checkout, put LibreOffice's `soffice` executable on your PATH, then run the following. The example recalculates eight temporary workbook copies, compares each with the independent arithmetic and runs the four Monte Carlo scenarios. The second command checks all 63 formula cells across the repository's 51 validation cases.

```sh
.venv/bin/python docs/examples/staffing_scenarios.py
.venv/bin/python scripts/independent/finance_workbook.py --output /tmp/atlas-workbook-check.json
```

For a manual check, change `Forecast!C5` on a copy. Read accepted tasks in `Forecast!C9` and profit in `Forecast!C12`. Select **Twelve more reviewers**, then change either expected yield in `Assumptions!C38` or complex share in `Assumptions!C33`. Restore the original input before testing the other change. [Executable example](../examples/staffing_scenarios.py) · [Original planning brief](../leadership/northstar.md)
