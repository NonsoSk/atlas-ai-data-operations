# Five investigations in Atlas

A client can accept a task, a finance model can forecast a delivery, and a grader can accept an artifact. Each decision has its own unit of evidence. All five investigations below use synthetic data and executable local software.

| Case study | Decision | Evidence to inspect |
|---|---|---|
| [Northstar delivery](northstar-delivery.md) | Release a corrected invoice task and recognize its fee once. | Source cells, returned and accepted attempts, frozen release item, client decision, five cost postings. |
| [Staffing and profitability](staffing-profitability.md) | Choose between changing reviewer capacity, overtime or the deadline. | Workbook assumptions, boundary tests and the distribution of outcomes over 1,500 trials. |
| [Quality prioritization](quality-prioritization.md) | Decide which attempts to investigate with a fixed review budget. | Group-held-out predictions, random baselines, false positives and synthetic-label limits. |
| [Agent evaluation](agent-evaluation.md) | Decide whether an agent actually completed an office task. | Two executions on identical inputs, saved artifact contents and the independent grader. |
| [Language data](language-data.md) | Decide whether a particular recording may be used in a release. | Simulated consent, review, speaker-level split, package membership and a withdrawal check. |

[Run the application](../operations.md) · [Browse technical documentation](../index.md) · [Check provenance and reproduce results](../reproduction.md)
