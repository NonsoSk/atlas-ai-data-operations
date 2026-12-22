# Atlas data dictionary

Synthetic data • Portfolio simulation

The dictionary below is generated from the runnable migrations and service schemas. The JSON companion records column types, nullability, defaults, keys, references, constraints and indexes. Internal role and project membership govern ownership. IDs are integers unless the schema declares otherwise. UTC economic event time is stored separately from actual audit time; financial amounts are whole USD cents.

The [lifecycle catalog](data-lifecycle.json) gives an accountable role, retention and lifecycle for each relation. [Stewardship and evidence](data-stewardship.md) explains the local reset and consent boundaries.

A task is the unit of accepted volume. Attempts preserve correction history. Reviewers and payments each have one-to-many relationships to the underlying work. Financial summaries aggregate signed business meanings at ledger grain before joining counts.

| Relation | Record grain | Primary key | References |
|---|---|---|---|
| `alembic_version` | One applied transactional schema head per operating database | version_num | — |
| `app_jobs` | One durable tenant- and owner-scoped job | id | projects, users |
| `attempts` | One immutable submission payload for a task revision; verdict can evolve | id | users, work_items |
| `brief_packages` | One assigned testable requirement of a brief revision | id | op_briefs, projects, users |
| `clients` | One fictional buying organization | id | — |
| `contract_statements` | One dated signed or draft brief version attached to its project agreement | brief_id | contracts, op_briefs |
| `contracts` | One project agreement between the client and operating organizations | id | organizations, projects |
| `dashboard_snapshots` | One checksummed set of scoped metrics at a recorded economic and system time | id | projects, users |
| `dataset_members` | One immutable record in a candidate version with source, lineage and split | version_id, external_id | attempts, dataset_versions, domains, work_items |
| `dataset_previews` | One operator-private draft import or accepted-work snapshot preview | id | dataset_versions, projects, users |
| `dataset_quarantine` | One rejected input row with its validation reason per candidate version | version_id, row_num | dataset_versions |
| `dataset_release_links` | One checksummed handoff from a candidate version to an audited release workflow | version_id | dataset_versions, op_releases, projects, users |
| `dataset_versions` | One immutable candidate dataset revision | id | dataset_previews, dataset_versions, projects, users |
| `domains` | One professional domain | id | — |
| `event_organizations` | One recorded organization for the actor of an audit event | event_id | op_events, organizations |
| `finance_invoice_lines` | One invoice allocation to an earned ledger posting | invoice_id, ledger_id | finance_invoices, ledger |
| `finance_invoices` | One immutable simulated invoice PDF and its checksum | id | projects, users |
| `finance_receipts` | One recorded settlement per invoice | invoice_id | finance_invoices, users |
| `finance_requests` | One adjustment awaiting independent authorization | id | ledger, projects, users, work_items |
| `finance_reversals` | One authorized reversal against a source posting | ledger_id | ledger, users |
| `ledger` | One economic posting with a unique source key and nonnegative USD cents | id | attempts, projects, users, work_items |
| `op_accounts` | One local login for a demo subject | user_id | users |
| `op_actions` | One corrective action | id | op_incidents, projects, users |
| `op_adjudications` | One immutable independent expert ruling on a dispute | id | attempts, op_disputes, users |
| `op_annotations` | One evidence-linked annotation | id | attempts, users |
| `op_assessments` | One blinded workforce assessment round | id | domains, projects, users |
| `op_attachments` | One original validated attachment | id | projects, users, work_items |
| `op_attempt_contract` | One pinned contract revision per submission attempt | attempt_id | attempts |
| `op_audio` | One validated synthetic or consented audio recording | sample_id | op_samples |
| `op_blind_assignments` | One time-bounded independent reviewer reservation for an attempt | id | attempts, projects, reviews, users |
| `op_briefs` | One revision of project requirements | id | projects, users |
| `op_changes` | One change with alternatives and decision | id | projects, users |
| `op_client_billing` | One billable accepted distinct task | task_id | op_items, work_items |
| `op_disputes` | One dispute or appeal on an attempt | id | attempts, projects, users |
| `op_drafts` | One saved task draft per author | task_id, user_id | users, work_items |
| `op_enrollment_workers` | One provisioned worker identity linked to a candidate enrollment | enrollment_id | op_enrollments, users |
| `op_enrollments` | One candidate intake and progression | id | domains, projects, users |
| `op_events` | One append-only action with economic and system times | id | projects, users |
| `op_findings` | One validation finding with disposition | id | attempts, projects, users |
| `op_imports` | One previewed or accepted import batch fingerprint | id | projects, users |
| `op_incidents` | One incident with owner and client update cutoff | id | projects, users |
| `op_items` | One frozen task/attempt per release and its audit/client decision | id | attempts, domains, op_releases, users, work_items |
| `op_language_decisions` | One language adjudication decision | sample_id | op_samples, users |
| `op_language_export_consents` | One recorded client delivery and transfer grant per speaker and consent version | speaker_id, consent_version | op_speakers, users |
| `op_language_lineage` | One sample dependency between language revisions | sample_id | op_samples |
| `op_language_reviews` | One independent language review | id | op_samples, users |
| `op_linguistic_qualifications` | One human-documented reviewer qualification by project, reviewer, language and dialect | project_id, user_id, language, dialect | projects, users |
| `op_login_fail` | One failed-login bucket | key | — |
| `op_members` | One user-project membership | user_id, project_id | projects, users |
| `op_milestone_sharing` | One client visibility authorization for a milestone version | milestone_id | op_milestones, users |
| `op_milestones` | One project milestone with optional predecessor | id | op_milestones, projects, users |
| `op_notes` | One internal note on a resource | id | projects, users |
| `op_notifications` | One persisted in-app notice for a project member | id | projects, users |
| `op_participant_collections` | One registration identifying a future participant collection with independent language review | speaker_id | op_speakers |
| `op_qualifications` | One project/domain worker qualification and reason | project_id, worker_id, domain_id | domains, projects, users |
| `op_quotas` | One active domain target per project | project_id, domain_id | domains, projects |
| `op_releases` | One frozen version of a sandbox release | id | op_releases, projects |
| `op_requests` | One idempotent request by owner | user_id, request_key | — |
| `op_sample_releases` | One inclusion of a sample in a versioned release | release_id, sample_id | op_releases, op_samples |
| `op_samples` | One source sample per subject | id | op_speakers, projects, users |
| `op_saved_views` | One named persisted filter set per project/user | id | projects, users |
| `op_segments` | One timestamped annotation within a recording | id | op_samples, users |
| `op_sessions` | One expiring local session | digest | op_accounts |
| `op_shifts` | One dated worker availability shift | id | projects, users |
| `op_skills` | One qualification per user and domain | user_id, domain_id | domains, users |
| `op_speaker_permissions` | One scoped consent decision per speaker | speaker_id | op_speakers, users |
| `op_speakers` | One synthetic consent subject | id | projects |
| `op_subscriptions` | One project/resource subscription | user_id, project_id, resource | projects, users |
| `op_task_meta` | One interactive task source specification | task_id | work_items |
| `op_training` | One assignment to train a worker on a version | id | projects, users |
| `op_versions` | One versioned schema/guideline/rubric bundle | project_id, revision | op_changes, projects |
| `op_withdrawals` | One remediation record for an affected subject/release | id | op_releases, op_speakers |
| `organization_memberships` | One dated organizational role for a worker or client | id | organizations, users |
| `organizations` | One operator or client legal organization, with an optional parent | id | clients, organizations |
| `payments` | One simulated cash settlement for a beneficiary | id | users |
| `plan_risks` | One owned project risk with probability, impact and response | id | projects, users |
| `plan_sprint_items` | One task assigned to a dated sprint | task_id | plan_sprints, users, work_items |
| `plan_sprints` | One project sprint with goal, dates and owner | id | projects, users |
| `projects` | One engagement under a client contract | id | clients, domains |
| `research_bands` | One project routing threshold set | project_id | projects |
| `research_dispositions` | One human disposition for a scored attempt | id | research_risk, users |
| `research_ratings` | One blinded human score per evaluator and recorded trace | id | research_runs, users |
| `research_requests` | One idempotent request for a research action by actor | user_id, request_key | projects, users |
| `research_risk` | One scored attempt | attempt_id | attempts, projects |
| `research_runs` | One scenario, benchmark, or evidence-backed model run | id | projects |
| `research_trace_authors` | One author identity pinned to a trace to enforce independent rating | run_id | research_runs, users |
| `reviews` | One independent review by one reviewer on an attempt | id | attempts, users |
| `rubric_anchors` | One rating anchor and criterion for a rubric dimension and score | id | rubric_dimensions |
| `rubric_dimensions` | One weighted evaluation dimension within a project rubric revision | id | op_versions |
| `team_memberships` | One dated team assignment of an organization member | id | organization_memberships, teams |
| `teams` | One named team in an organization | id | organizations |
| `users` | One fictional identity with one primary role | id | clients |
| `work_items` | One distinct task, across all corrections and reviews | id | domains, projects, users, world_templates |
| `world_calendar` | One day in the generator window | day | — |
| `world_deliveries` | One historical delivery and optional client decision per task | task_id | attempts, work_items |
| `world_manifest` | One immutable simulated baseline sign-off per namespace | id | users |
| `world_meta` | One namespace setting | key | — |
| `world_migrations` | One applied schema revision | version | — |
| `world_quotas` | One contractual domain target per project | project_id, domain_id | domains, projects |
| `world_rates` | One effective-dated USD rate per worker | user_id, effective_at | users |
| `world_schedule` | One capacity-constrained contributor or reviewer interval in a chronological v3 history | event_kind, event_id | attempts, users |
| `world_seed_log` | One resumable generator stage | stage | — |
| `world_settlements` | One allocated earned posting per payment | payment_id, ledger_id | ledger, payments |
| `world_templates` | One domain-specific task template and source modality | id | domains |
| `world_workers` | One worker availability/qualification profile | user_id | domains, users |

## Record retention

The signed baseline is preserved separately from the interactive namespace. Store originals, review decisions, ledger postings and immutable packages for the local project lifetime. A user's reset restores the disposable copy. Session rows cease to authorize access at expiry. Consent withdrawal blocks future collection exports and records prior releases requiring remediation. The protected evaluation companion and local credentials are excluded from client downloads. Production retention periods and organizational identity policy require a separate deployment decision.

The source generator's configuration, example records and checksums are in the engineering sample and world receipts. No instructor labels appear in either artifact.
