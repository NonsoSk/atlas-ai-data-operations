# Session permissions

Synthetic data • Portfolio simulation

Each permission is checked again at the server. Project membership limits both lists and deep links. Internal roles receive project memberships in the local seed. The client membership also has to match the project client. An administrator can provision controlled demo data. Production provisioning needs a distinct identity provider.

| Workspace | admin | lead | executive | operations | contributor | reviewer | expert | qa | finance | client |
|---|---|---|---|---|---|---|---|---|---|---|
| Operations overview | Yes | Yes | Yes | Yes | — | — | — | Yes | Yes | — |
| Client briefs | Yes | Yes | — | Yes | — | — | — | — | — | Yes |
| Milestones & planning | Yes | Yes | Yes | Yes | — | — | — | — | Yes | Yes |
| Workforce operations | Yes | Yes | — | Yes | Yes | Yes | — | — | — | — |
| Task queue | Yes | Yes | — | Yes | Yes | — | — | — | — | — |
| Independent review | Yes | Yes | — | Yes | — | Yes | Yes | Yes | — | — |
| Quality findings | Yes | Yes | — | Yes | — | — | Yes | Yes | — | — |
| Expert adjudication | Yes | Yes | — | — | Yes | Yes | Yes | Yes | — | — |
| Agent benchmarks | Yes | Yes | — | — | — | — | Yes | Yes | — | — |
| Finance & planning | Yes | Yes | Yes | — | — | — | — | — | Yes | — |
| Risk & incidents | Yes | Yes | Yes | Yes | — | — | — | Yes | — | — |
| Dataset releases | Yes | Yes | — | Yes | Yes | — | Yes | Yes | — | — |
| Client portal | Yes | Yes | Yes | Yes | — | — | — | — | — | Yes |
| Operations assistant | Yes | Yes | Yes | Yes | — | — | Yes | Yes | Yes | — |
| Audit trail | Yes | Yes | — | Yes | — | — | — | Yes | Yes | — |

## Mutation permissions

| Module | Action | Required roles |
|---|---|---|
| requirements | Request a change | client, lead, operations, admin |
| requirements | Add clarification | lead, client, operations |
| requirements | Estimate alternatives | lead, operations |
| requirements | Sign proposal | client |
| requirements | Launch training pilot | lead |
| requirements | Add comment | lead, operations, admin, client |
| projects | Add milestone | lead, operations, admin |
| projects | Subscribe to alerts | lead, operations, admin, executive, finance, client |
| projects | Update milestone | lead, operations, admin |
| projects | Approve for client | lead, admin |
| projects | Mark alert read | lead, operations, admin, executive, finance, client |
| projects | Add comment | lead, operations, admin, executive, finance |
| workforce | Register candidate | lead, operations, admin |
| workforce | Allocate qualified worker | lead, operations, admin |
| workforce | Complete assigned training | contributor |
| workforce | Record qualification | lead, operations, admin |
| workforce | Assign blind assessment | lead, operations, admin |
| workforce | Submit assigned assessment | contributor, reviewer |
| workforce | Review qualification | lead, operations, admin |
| workforce | Appeal restriction | contributor, reviewer |
| workforce | Set availability | lead, operations, admin |
| tasks | Create task | lead, operations, admin |
| tasks | Preview CSV | lead, operations, admin |
| tasks | Import CSV | lead, operations, admin |
| tasks | Claim task | contributor |
| tasks | Assign worker | lead, operations, admin |
| tasks | Save draft | contributor |
| tasks | Submit demonstration | contributor |
| tasks | Attach source | lead, operations, admin, contributor |
| tasks | Migrate task version | lead, admin |
| tasks | Add comment | lead, operations, admin, contributor |
| review | Record blind review | reviewer, expert, qa |
| review | Add annotation | reviewer, expert, qa |
| review | Reserve blind review | reviewer, expert, qa |
| review | Release reservation | reviewer, expert, qa |
| review | Escalate to expert | reviewer, expert, qa |
| quality | Record disposition | lead, qa, expert |
| adjudication | Adjudicate | expert |
| adjudication | Appeal decision | contributor, reviewer, lead, operations |
| incidents | Declare incident | lead, qa, operations, admin |
| incidents | Hold affected cohort | lead, qa, operations, admin |
| incidents | Assign remediation | lead, qa, operations, admin |
| incidents | Verify recovery | lead, qa, operations, admin |
| incidents | Reopen incident | lead, qa, operations, admin |
| incidents | Add comment | lead, operations, admin, qa |
| datasets | Freeze release | lead, qa, admin |
| datasets | Register synthetic speaker | lead, operations, qa, expert, admin, contributor |
| datasets | Collect language sample | lead, operations, qa, expert, admin, contributor |
| datasets | Verify synthetic sample | expert, qa |
| datasets | Withdraw consent | lead, operations, admin, contributor |
| datasets | Record sample audit | qa, expert |
| datasets | Publish eligible release | lead, admin |
| datasets | Withdraw release | lead, admin |
| datasets | Annotate recording | lead, operations, qa, expert, admin, contributor |
| datasets | Adjudicate language sample | expert |
| datasets | Record verifier qualification | lead, admin |
| client | Decide on release item | client |
| audit | Advance demo clock | admin |

Independent financial approvals and invoice issue require finance or administration. Expense requests also permit a lead. Application checks disallow self-review, stale approvals, duplicate billing, cross-project downloads and reads of hidden evaluation data through the client portal.
