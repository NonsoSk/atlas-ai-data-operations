# Annotation, calibration and audit handbook

Synthetic data • Portfolio simulation

## Prepare a demonstration

Read the pinned schema, guideline revision and rubric before starting. Check the downstream task and allowed tools in the client brief. Read the original source file, and keep source identifiers, cell boundaries, units and the observation cutoff with the claim. When evidence is missing, return the work or abstain with a precise explanation. Preserve original files when revising a submission. An incorrect detail never justifies requesting a worker's private reasoning.

## Signed-invoice exercise

The Northstar worksheet represents amounts in cents. Cells B2 and B3 contain 12,050 and 8,750. Cell B4 contains a credit of −1,250. The supported total is 19,550. An answer of 20,800 omits the credit. Reference B2:B4, the source name and unit. The automated check raises a critical finding when the signed total differs. A reviewer can request a correction and identify the exact source range. A corrected accepted attempt receives a new ID.

For the ambiguous boundary exercise, two reviewers independently assess a source citation that names the sheet and omits the range. Each records a confidence level, applicable rubric, decision, evidence and rationale. The expert reads the competing anonymous votes only after the blind decisions are recorded. They may accept, return or request corrective training. Journal an appeal without rewriting the original votes. The agreement screen uses paired reviewer observations. The calibration example uses two simulated rounds on identical cases; it demonstrates prevalence effects, rather than independently observed training efficacy.

## Evidence conventions

| Work type | Evidence to preserve and inspect |
|---|---|
| Text and spans | Source passage or increasing offsets, label, rationale and confidence |
| Workbook and chart | Sheet/range or chart observation, units, sign and result |
| SQL | Allowed tool, scoped query or source reference and returned rows |
| Image regions | Normalized left, top, right and bottom with increasing bounds |
| Audio and screen sequence | Synthetic fixture, increasing time interval, transcript or visible state |
| Pairwise preference and rubric ratings | Presentation order, selected answer, scoring anchor, abstention reason when appropriate |

## Northstar audit protocol

Freeze a manifest before collecting decisions. The version declares the names, scope, quotas, sample design and seed. A full engagement release must meet every contracted quota. The separately negotiated evidence pilot requires its declared primary domain. Inspect each critical finding, rights, split-group separation, review completion and schema. A release with outstanding critical issues stays frozen.

Use a simple random sample of 500 when the frozen population exceeds 500. Smaller frozen populations use a census. Never substitute a risk queue for this probability sample. The auditor must be independent of both creation and prior review of that attempt. Under the sampling rule compare the one-sided 95% Wilson lower bound with 0.98 using z = 1.64485362695. Under a census compare the exact observed correct fraction. At n=500 the sample-bound fixtures accept 500 correct and reject 480. The full audit plan and cleared gates accompany the package. A failed frozen fingerprint cannot be sampled repeatedly. A material correction creates a new version and requires new validation.

## Interpret findings

An unusually long valid attempt can resemble an anomaly. Timing, nationality or language alone cannot justify a restriction. An authorized human must inspect source evidence and log a reason for a disposition. Simulated labels support controlled experiments. They do not establish real-world accuracy or linguistic authenticity. The Ehugbo collection starts empty. Withdrawn speakers must be excluded from subsequent exports and affected prior deliveries flagged for remediation.

## Domain-level audit reporting

Internal release details and the executive report data include each domain's frozen population, selected count, completed decisions and correct decisions. When the original sample is complete and every domain is represented, the descriptive estimate weights each domain accuracy by its share of the frozen population. A missing domain suppresses the point estimate. Its interval permits every possible binary outcome in the unobserved domain.

Conditioning on the domain sample counts makes each within-domain draw a simple random sample without replacement. Atlas inverts the hypergeometric tails for compatible correct totals and uses Bonferroni coverage across domains. Summing the simultaneous count bounds and dividing by the frozen population yields a conservative two-sided 95% interval. A census has exact bounds. An incomplete audit suppresses the aggregate interval. Publication still uses the original predeclared global rule. [Estimator](../../atlas/audit_statistics.py) · [Exact coverage and known-answer tests](../../tests/test_audit_statistics.py)
