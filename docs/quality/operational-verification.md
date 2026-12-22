# Northstar operational verification

Synthetic data • Portfolio simulation

Run `.venv/bin/python -m pytest tests/test_ops_workflows.py -q` against the isolated test namespaces. On Windows use `.venv\Scripts\python.exe`. The execution receipt is in `evidence/operations-tests.txt`. No test performs payroll, contacts a customer or calls an external model.

| Scenario | What the checks establish |
|---|---|
| Invoice credit and billing | An incorrect 20,800-cent submission flags the omitted credit. A reviewer returns it. A distinct 19,550-cent attempt passes independent review and an independent census. A client rejection creates a subsequent correction. Retried acceptance recognizes the task once. The earlier package retains its bytes. |
| Permission and session boundaries | Every role's visible powered module opens. Cross-tenant searches, counts, downloads and details are denied. A role cannot supply its own privilege. Explicit logout and expiration invalidate the session. Private milestones and internal notes are excluded from client views. |
| Concurrent work | Separate SQLite connections compete for a claim. One write wins and the stale version receives a conflict. An expired lease prevents draft edits until reassignment. The new owner does not inherit the previous worker's draft. |
| Contract change | A lead records clarification, estimate and alternatives. A client signs the proposal. Pilot training and schema change pin revised fields only to applicable tasks. An old task requires a logged migration. A new required field is enforced before submission and retained on its attempt. |
| Independent review and appeals | Two independent sessions contest one review slot. The winner can release it, and either economic or real-time expiry restores availability. Eligibility is rechecked before voting. The vote retains its assignment ID and the queue hides other reviewers’ rationales. An expert adjudication and a later independent appeal decision remain separately accessible. Direct escalation records an abstention and opens a dispute. |
| Uploads, import and workforce | Malformed attachments fail, accepted bytes can be retrieved only within scope, and invalid rows appear in the import preview. Blinded assessments have source-bound arithmetic checks. Restrictions and appeals require human review; an original decision maker cannot decide their own appeal. Zero-hour shifts block work. Automatic allocation checks the eligible pool, hours, rate, required language, queue and due date. |
| Incident and access history | Containment, remediation, verification and reopening persist; dependent milestones cannot complete before their prerequisite. Audit history records the authenticated actor, project, economic and system times, correlation ID and bounded before/after values. |
| Release contract | An independent sample cannot rescue an explicitly prohibited tool or a missing field required by a pinned schema. Historical chart, image, audio and screen operations belong to the signed local annotation tool family. Frozen records retain the actual recorded tool. |
| Partition repair | Two different template IDs can cite the same canonical public source. A conflicting split blocks publication. Freezing a corrected version with source-and-template connected components keeps every linked template and source together. The first version's split membership is retained. |
| Language consent | A real PCM WAV fixture is verified with independent timestamps, two blind decisions and expert adjudication. A separately parsed release contains the original WAV bytes, consent version and segments. Withdrawal denies both playback and release download. Ehugbo has zero synthetic speakers. |
| Full-volume contract boundary | An isolated known-answer fixture constructs 50,000 distinct accepted attempts across fifteen domains. It freezes a 500-item probability sample before inspecting it. Each sampled record is checked against its fixed arithmetic reference; the one-sided Wilson gate passes and a separate ZIP reader counts exactly 50,000 exported records. This capacity test does not count toward the independently generated Northstar backlog or its operating results. |

The browser receipts in `evidence/browser` separately identify actions performed through visible UI controls, authenticated HTTP calls made inside browser sessions, screenshot dimensions, JavaScript errors and restart verification. Worker allocation and finance predictions use simulation assumptions. A successful browser or SQL test establishes the behavior of the local build under the recorded conditions.

## Module boundaries in this build

| Module | How to interpret the verified behavior |
|---|---|
| Executive dashboard | The period view reports economic events through an explicit UTC cutoff. Current task states and frozen historical snapshots answer different questions. Keep the stated time basis when reconciling figures. |
| Client briefs | Approvals use fictional, authenticated client accounts. The signed financial and quality commitments are simulation inputs. |
| Projects | Milestone, dependency, alert and approval changes persist locally. Client updates and notifications stay in the application. Newly edited private milestone details require explicit sharing. |
| Workforce | Allocation ranks eligible workers under the recorded skill, language, shift, queue, deadline and rate constraints. Its handling-time estimates and its synthetic workforce retention counts have no external HR validation. |
| Tasks | The task CSV action previews up to 200 rows per request. Attachments have a 512 KB limit. The eight-hour claim lease follows the adjustable demo clock. |
| Annotation | Browser evidence covers the supported source editors on controlled fixtures. Shared media assets and synthetic judgments cannot establish accuracy on a professional expert population. |
| Automated QA | Model comparisons use synthetic labels and held-out synthetic work. Human reviewers retain disposition authority. Estimated review savings depend on the assumed audit capacity. |
| Adjudication | Overturn compares the latest completed expert decision with the earliest substantive blind vote. Recurrence requires a later disputed attempt for the same task, so the estimate depends on follow-up duration. Empty comparison sets remain unknown. |
| Agent benchmarks | The two local agent baselines execute bounded synthetic cases. Their recorded outcomes describe those baselines and cases. External provider performance and general autonomous-agent capability remain unmeasured. |
| Finance | Posted amounts are simulated integer-cent events. Scenario completion dates, delivery probability and margin are conditional estimates under the entered staffing, cost and yield assumptions. |
| Risk and incidents | Cohort and task-mix comparisons support investigation. Human investigators record evidence and ownership before closing containment. Observational changes alone cannot establish a real-world cause. |
| Datasets and language | Withdrawal blocks future server playback and package downloads. Previously downloaded bytes require downstream remediation. Browser capture used a generated audio source. Real microphone hardware and authentic Ehugbo speech or native-speaker verification remain untested. |
| Client portal | The client decides each frozen item separately and downloads the release while its rights remain active. The demo uses local sessions and local artifacts. |
| Operations assistant | Supported questions use scoped, bounded analytic functions and templated explanations. Live external model calls and unrestricted query execution are disabled in the baseline. |
| Audit and administration | Economic timestamps can advance independently of the real UTC audit clock. The append-only application log protects workflow history inside the local service. Production identity federation, managed secrets and external log retention require deployment work. |

The regression inventory identifies each successful operational action by test name. The browser receipts distinguish direct form submissions from API calls, verify independent consumer readback and preserved release bytes, and document the separate audio capture exercise. [Action inventory](../../evidence/operation-actions.json) · [Suite result](../../evidence/operation-suite.txt) · [Browser workflow](../../evidence/browser/interaction.json) · [Package consumer](../../evidence/browser/consumer.json) · [Restart](../../evidence/browser/restart.json) · [Language capture](../../evidence/browser/language.json)

The Northstar guide gives role-specific reproduction steps. The independent audit and requirement matrix state project-wide verification status and deployment limits. [Northstar guide](../northstar-demo.md) · [Audit plan](../annotation-and-audit.md) · [Independent acceptance audit](../acceptance-audit.md) · [Requirement matrix](../acceptance-matrix.md)
