# Northstar delivery | What did one corrected invoice cost?

A spreadsheet demonstration reported **$208.00**. The simulated client needed a signed total and enough evidence to repeat the calculation. Northstar task **5098** was worth $30 on acceptance. Releasing the first answer would have passed a $12.50 error to the client.

![Northstar task evidence showing the signed invoice cells and the negative credit](../assets/invoice-evidence.webp)

## One task, two submissions, one bill

The source was `northstar-ledger.csv`. Its three cells held 12,050, 8,750 and −1,250 US cents. The first submission added only the positive amounts. The source instruction required the signed sum and a range the auditor could inspect. The release pinned the approved project brief at revision 2. Task 5098 used guideline and rubric revision 1. A separate change request introduced a new range field for the Harbor cohort. [Frozen source, versions and trace](../assets/evidence/northstar-pilot.json)

| Stage | What the records show |
|---|---|
| Submit and return | Attempt 5001 cited B2:B4 and reported 20,800 cents. A critical finding identified the omission. Reviewer 101 returned it, citing the credit at B4. |
| Correct and review | Attempt 5002 reported **19,550 cents**. The reviewer recomputed the range and accepted the second attempt. The first decision remained in the history. |
| Freeze and audit | Release 3 froze the corrected attempt under a one-item domain-7 pilot quota. Independent auditor 132 checked the whole pilot. All 12 gates passed, including source validity, batch containment and the fresh audit. |
| Deliver and recognize | The client accepted the release item. Its unique task billing record produced one $30 posting. The separate consumer read CSV, JSONL and Parquet, verified 11 file checksums and the browser downloaded identical package bytes after restart. |

An unreviewed correction or a frozen batch missing its independent audit stays on hold. The full contract covers 50,000 accepted tasks across 15 domains. This pilot met its own smaller quota. A later correction can create another release item. A per-task billing row, a check for earlier revenue and a unique ledger source key prevent an additional recognition. [Release rules](../../atlas/releases.py) · [Billing constraint](../../migrations/020_operations.sql) · [Rejected delivery and retry test](../../tests/test_ops_workflows.py)

## Who earned what?

| Northstar project, demo v2, seed 42 | Before | After | Change |
|---|---:|---:|---:|
| Distinct accepted tasks | 142 | 143 | +1 |
| Simulated earned revenue | $3,000.00 | $3,030.00 | +$30.00 |
| Attributable cost | $3,630.32 | $3,652.33 | +$22.01 |
| Revenue less cost | −$630.32 | **−$622.33** | **+$7.99** |

Two handling entries at $6.94, two reviews at $2.65 and a $2.83 independent audit explain the $22.01. The $12.50 credit belongs to the example invoice. Correcting it earned $7.99 for the project after those costs accrued. The archived run at revision `22976ea` used $19 in handling and review, yielding $11 and a $610.83 project loss. A later audit added current task pricing to that older starting balance. Fresh seeding also prices three earlier pilot audits at $2.83 apiece. The trace preserves all three comparisons. [Run evidence](../assets/evidence/northstar-pilot.json) · [Historical transaction trace](../../evidence/browser/financial-impact.json)

## Repeat the checks

Use a disposable checkout. The browser harness refreshes evidence and reports in that checkout. From its root, use Python 3.14, Node, npm and local Chromium. Install Chromium with `npx playwright install chromium` if needed.

```sh
python3 atlasctl.py seed --name sql-check --profile demo
npm ci
.venv/bin/python scripts/browser_test.py --port 18937
.venv/bin/python -m pytest -q tests/test_ops_workflows.py::test_workflow_and_download
```

Read `evidence/browser/financial-impact.json` for the transaction and `reports/corrected-pilot/report-data.json` for the resulting dashboard totals. To run the independent baseline reconciliation, execute this from the same root. It aggregates accepted tasks and money separately before combining the totals. [SQL](../examples/northstar-totals.sql) · [Role-by-role UI walkthrough](../northstar-demo.md)

```sh
.venv/bin/python - <<'PY'
from pathlib import Path
import sqlite3

database = Path("data/sql-check/atlas.sqlite").resolve()
with sqlite3.connect(database.as_uri() + "?mode=ro", uri=True) as conn:
    print(conn.execute(Path("docs/examples/northstar-totals.sql").read_text()).fetchone())
# (accepted tasks, revenue cents, cost cents, revenue minus cost cents)
# (142, 300000, 363032, -63032)
PY
```
