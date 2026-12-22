"""Build the project-leadership and portfolio handover from signed local evidence."""
import json
from pathlib import Path
from collections import Counter
ROOT=Path(__file__).resolve().parents[1]
def load(path):return json.loads((ROOT/path).read_text())
def write(file,text):
    destination=ROOT/file;destination.parent.mkdir(parents=True,exist_ok=True);destination.write_text(text.strip()+'\n')
def main():
    data=load('reports/demo/report-data.json'); scenarios=load('reports/research/simulations.json')['runs'];bench=load('reports/research/benchmark.json'); metric={x['key']:x for x in data['metrics']}; cutoff=data['cutoff']
    label='Synthetic data • Portfolio simulation';t=data['project'];cost=metric['cost']['value'];rev=metric['recognized_revenue']['value']
    options=['| Alternative | Expected accepted | On-time trials | Forecast cost | Margin | Constraint |','|---|---:|---:|---:|---:|---|']
    for x in scenarios:
        options.append(f'| {x["name"]} | {x["expected_accepted"]:,} | {round(x["deadline_probability"]*x["trials"]):,} / {x["trials"]:,} | USD {x["forecast_cost_cents"]/100:,.0f} | {x["margin"]:.1%} | {", ".join(x["binding_constraints"])} |')
    options='\n'.join(options)
    write('docs/leadership/northstar.md', f"""# Northstar engagement file

{label}

The operating figures in this engagement file use the 5,000-attempt v2 demo. The 500,000-attempt chronological v3 namespace has its own source signature. Archived v2 full and stress studies retain their original denominators and model evidence.

## Charter and statement of work

Emmanuel Hyacinth Ibe owns the portfolio implementation. Inside the simulation, Ari Lake 001 is accountable for delivery and Ari Quill 134 represents Northstar Office. The contract runs from {t['start_at'][:10]} to {t['due_at'][:10]}. The eight-week planning target is {t['target']:,} distinct accepted demonstrations across 15 contracted domains for USD {t['contract_cents']/100:,.0f}. The client needs reproducible trajectories for invoice reconciliation, SQL, spreadsheet analysis and decision reports. Synthetic payroll and release decisions have no external effect.

| Business requirement | Technical acceptance | Responsible | Evidence |
|---|---|---|---|
| Reproduce a model-facing result | Frozen attempt links to source, tool, pinned rubric and schema | Ari Lake 001, lead | Dataset release manifest |
| Represent contracted diversity | Full release meets domain-specific quotas | Ari Lake 131, operations | world_quotas and release checks |
| Make accuracy auditable | Freeze sample before review and meet the predeclared statistical rule | Ari Cove 132, QA | Audit decisions and Wilson/census gate |
| Bill accepted deliveries once | Unique task economic event and immutable invoice lines | Ari Grey 133, finance | Ledger, client billing and invoice readback |
| Protect client scope | Every lookup and download requires membership | Ari Elan 129, administrator | Role and tenant integration tests |

## RACI and milestones

| Work package | Responsible | Accountable | Consulted | Informed | Exit condition |
|---|---|---|---|---|---|
| Translate the brief | Lead | Client | Operations, QA | Contributors | Approved schema, examples and exceptions |
| Run pilot | Operations | Lead | QA and reviewers | Client | Candidate cohort trained; prior tasks retain their version |
| Resolve evidence dispute | Independent reviewer | Expert | QA | Lead and contributor | Reasoned decision against pinned rubric |
| Release candidate | QA | Lead | Expert and finance | Client | Eligible snapshot and independent audit |
| Client decision | Client | Client | Lead | Finance | Accepted and rejected items traced without duplicate revenue |

"""+'\n'.join(f'- {r["due_at"][:10]} · {r["title"]} · {r["status"]} · {r["owner"]}' for r in data['milestones'])+f"""

## Staffing and scenario decision

The baseline assumes {scenarios[0]['parameters']['contributors']} contributors and {scenarios[0]['parameters']['reviewers']} reviewers. Contributors have skill-constrained simple and complex pools. Reviewer time includes independent audit coverage. These modeled planning experiments start at the frozen clock and cover their own horizon. They do not forecast a fresh eight weeks of work inside the existing October–December contract.

{options}

For the planning exercise, compare additional reviewers with a deadline extension before committing to an immediate rollout. Review and audit hours constrain the baseline. Added reviewers still leave a material probability of missing the target. The lead should record the selected plan and rationale against the change request; the simulator preserves each named plan. Forecasts are conditional on the specified synthetic mix, ramp, productivity, yield and budget.

## Change request and decision log

On 1 December the fictional client requests a range for every tool result so its evaluation team can replay signed totals. Product favors immediate coverage. Engineering proposes a pilot to preserve unrelated deliveries and examine reviewer disagreement. For the walkthrough, immediate rollout assumes USD 2,200 of training impact and three working days; the alternative trains Harbor first and retains the existing contract for other work. Record both assumptions, obtain client sign-off and keep the existing version on open work until a logged migration. The fixture starts before sign-off so an interviewer can execute the decision.

## Risk register and sprint report

| Trigger | Impact | Mitigation and evidence | Owner | Next checkpoint |
|---|---|---|---|---|
| Missing cell references in Juniper | Held records are excluded from release | Inspect source ranges, compare matched cohorts, correct and independently re-audit | Ari Cove 132 | 1 Dec, 12:00 UTC |
| Increasing share of complex tasks | Portfolio first-pass yield can decline even if within-domain quality is stable | Compare like tasks and guideline versions before attribution | Ari Lake 001 | 2 Dec, 00:00 UTC |
| Review demand exceeds staffed capacity | Acceptance and cash timings slip | Compare reviewed-volume distributions and saved staffing alternatives | Ari Grey 133 | Upcoming pilot handoff |

At {cutoff}, {metric['throughput']['value']:,} distinct Northstar tasks in the demo are accepted and recognized simulated revenue is USD {rev:,.2f} against USD {cost:,.2f} of attributable costs. The demo contains a scaled portfolio. Never extrapolate this ratio into a full-program customer outcome. Current release statuses, next updates and owners come from the operating report. [Client update](../../reports/demo/client-update.md) · [Incident review](../../reports/demo/incident-review.md)

## Retrospective and build roadmap

The first population checks exposed a historical delivery path that permitted a missing reference. Generator v2 retains the original review outcome and excludes that attempt from delivery. A browser test tried to deliver a valid calculation in the wrong pilot domain; the release gate blocked it. The test now reads the contracted domain from the project. A mobile overflow found at 390 px was fixed and retested. These are measured implementation findings. The fictional incident's causal status remains as recorded by the lead.

The build progressed from roles and a signed seed, through a complete corrected delivery, independently checked populations, risk models, finance, benchmarking and language workflows, to browser and scale checks. The acceptance register contains remaining validation boundaries. [Progress](../../PROGRESS.md) · [Acceptance register](../acceptance-matrix.md)
""")
    write('docs/portfolio/case-studies.md',f"""# Archived Atlas component summaries

{label}

These summaries use the original report snapshots. The [case study library](../case-studies/index.md) follows the current implementation and links to reproduced results.

## 1. Requirements, delivery and project leadership

A fictional buyer asked for reproducible tool evidence after production had started. The client and lead turned that request into alternatives, signed off on a pilot and assigned training. An existing task retained its old schema until explicitly migrated. A five-role browser workflow persisted a corrected release over a service restart. Review the live change log and rerun the browser suite in an isolated namespace. [Workflow evidence](../../evidence/browser/interaction.json) · [Restart check](../../evidence/browser/restart.json)

## 2. Workforce quality and anomaly detection

A missing-source rule can find unsupported claims and still flag valid work. Errors and time alone cannot establish misconduct. Models were trained offline with held-out tasks, contributors and template families. The million-attempt stress rule flagged 48,063 records; 11,555 of those disagreed with the generator's correctness label. The research report compares review queues at equal capacity and distinguishes audit sampling from risk prioritization. [Stress check](../../evidence/world/stress-anomaly.json) · [Full model card](../../reports/research/full/model-card.json)

## 3. Agent evaluation and benchmarking

A benchmark grader should inspect the saved artifact as well as the final claim. The suite expands {bench['templates']} domain/family combinations into {bench['cases']:,} cases. Both agents are local deterministic programs. The careful agent passed {bench['results']['careful']['successes']:,}; the shortcut agent passed {bench['results']['shortcut']['successes']:,}. The replay archive preserves controlled inputs, public actions and outputs. No commercial model performance is implied. [Scorecard](../../reports/research/benchmark.json) · [Replays](../../reports/research/benchmark-replays.zip)

## 4. Capacity and profitability

The exercise distinguishes expected volume from the probability of meeting a deadline. A simple 50,000-task example needs 58,824 attempts at 85% yield and 123 contributors before buffer. The constrained simulation separately models contributor skill mix, reviewer capacity and rework. In the recorded 1,500-trial comparison, twelve additional reviewers raised expected accepted volume from {scenarios[0]['expected_accepted']:,} to {scenarios[2]['expected_accepted']:,}. Its on-time probability was {scenarios[2]['deadline_probability']:.1%}. This is a planning simulation with invented rates. [Model inputs and trials](../../reports/research/simulations.json) · [Editable model](../../reports/research/northstar-financial-model.xlsx)

## 5. Dataset lineage and multilingual research

A frozen package links each item to a specific accepted attempt and rubric. Client rejection and subsequent correction create new records. A signed version's bytes remain stable. A separate language collection registers consent, assigns speaker-disjoint splits and records independent verification. Withdrawal blocks future use and flags earlier releases for remediation. English samples and tones are synthetic. The Ehugbo option has no seeded speech, translation or native approval. [Independent package](../../evidence/browser/release.zip) · [Intent evaluation](../../reports/research/intent-card.json)
""")
if __name__=='__main__':main()
