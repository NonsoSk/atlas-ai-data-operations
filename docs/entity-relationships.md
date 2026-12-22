# Atlas entity relationships

Synthetic data • Portfolio simulation

One commissioned task can have several submissions. Each review votes on one attempt. Freezing a release makes a new item that references the exact attempt, so later rework can be inspected alongside the original. A client accepts or returns a release item. The billing path separately checks prior earnings on that task. [Release and finance trace](case-studies/northstar-delivery.md)

```mermaid
erDiagram
    PROJECTS ||--o{ WORK_ITEMS : commissions
    WORK_ITEMS ||--o{ ATTEMPTS : receives
    ATTEMPTS ||--o{ REVIEWS : receives
    ATTEMPTS ||--o{ OP_ITEMS : supplies
    OP_RELEASES ||--o{ OP_ITEMS : freezes
    OP_ITEMS ||--o| OP_CLIENT_BILLING : bills
```

<details>
<summary>Show the wider operating schema</summary>


```mermaid
erDiagram
    CLIENTS ||--|| ORGANIZATIONS : represents
    ORGANIZATIONS ||--o{ ORGANIZATION_MEMBERSHIPS : dates
    ORGANIZATIONS ||--o{ TEAMS : owns
    ORGANIZATION_MEMBERSHIPS ||--o{ TEAM_MEMBERSHIPS : assigns
    TEAMS ||--o{ TEAM_MEMBERSHIPS : includes
    USERS ||--o{ ORGANIZATION_MEMBERSHIPS : joins
    ORGANIZATIONS ||--o{ CONTRACTS : signs
    PROJECTS ||--|| CONTRACTS : commissions
    CONTRACTS ||--o{ CONTRACT_STATEMENTS : versions
    OP_BRIEFS ||--o| CONTRACT_STATEMENTS : records
    OP_VERSIONS ||--o{ RUBRIC_DIMENSIONS : weights
    RUBRIC_DIMENSIONS ||--o{ RUBRIC_ANCHORS : scores
    OP_EVENTS ||--o| EVENT_ORGANIZATIONS : attributes
    OP_DISPUTES ||--o{ OP_ADJUDICATIONS : resolves
    DATASET_PREVIEWS ||--o| DATASET_VERSIONS : commits
    DATASET_VERSIONS ||--o{ DATASET_MEMBERS : freezes
    DATASET_VERSIONS ||--o{ DATASET_QUARANTINE : explains
    ATTEMPTS ||--o{ DATASET_MEMBERS : sources
    DATASET_VERSIONS ||--o| DATASET_RELEASE_LINKS : signs
    OP_RELEASES ||--o| DATASET_RELEASE_LINKS : receives
    OP_SAMPLES ||--o{ OP_LANGUAGE_REVIEWS : verifies
    OP_SAMPLES ||--o{ OP_SEGMENTS : annotates
    USERS ||--o{ WORLD_SCHEDULE : works
    ATTEMPTS ||--o{ WORLD_SCHEDULE : schedules
    CLIENTS ||--o{ PROJECTS : commissions
    USERS ||--o{ OP_MEMBERS : joins
    PROJECTS ||--o{ OP_MEMBERS : scopes
    PROJECTS ||--o{ WORLD_QUOTAS : contracts
    DOMAINS ||--o{ WORLD_QUOTAS : partitions
    PROJECTS ||--o{ OP_BRIEFS : versions
    PROJECTS ||--o{ OP_CHANGES : negotiates
    OP_CHANGES ||--o{ OP_VERSIONS : approves
    PROJECTS ||--o{ WORK_ITEMS : commissions
    WORLD_TEMPLATES ||--o{ WORK_ITEMS : defines
    USERS ||--o{ ATTEMPTS : submits
    WORK_ITEMS ||--o{ ATTEMPTS : retries
    ATTEMPTS ||--o{ REVIEWS : evaluates
    USERS ||--o{ REVIEWS : decides
    ATTEMPTS ||--o{ OP_FINDINGS : flags
    ATTEMPTS ||--o{ OP_DISPUTES : contests
    ATTEMPTS ||--o{ LEDGER : accrues
    PAYMENTS ||--o{ WORLD_SETTLEMENTS : settles
    LEDGER ||--o| WORLD_SETTLEMENTS : allocated
    ATTEMPTS ||--o| WORLD_DELIVERIES : delivers
    PROJECTS ||--o{ OP_RELEASES : freezes
    OP_RELEASES ||--o{ OP_ITEMS : includes
    ATTEMPTS ||--o{ OP_ITEMS : snapshots
    OP_ITEMS ||--o| OP_CLIENT_BILLING : invoices
    OP_SPEAKERS ||--o{ OP_SAMPLES : grants
    OP_SAMPLES ||--o{ OP_SAMPLE_RELEASES : includes
    OP_RELEASES ||--o{ OP_SAMPLE_RELEASES : tracks
    OP_SPEAKERS ||--o{ OP_WITHDRAWALS : withdraws
    PROJECTS ||--o{ OP_INCIDENTS : investigates
    OP_INCIDENTS ||--o{ OP_ACTIONS : remedies
    PROJECTS ||--o{ OP_EVENTS : audits
    PROJECTS ||--o{ RESEARCH_RUNS : measures
```

</details>

The diagram follows the core delivery, workforce and financial paths. The generated schema dictionary enumerates every persisted column, foreign key, index and constraint.
