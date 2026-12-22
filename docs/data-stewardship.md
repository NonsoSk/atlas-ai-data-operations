# Data stewardship in a disposable Atlas installation

Synthetic data • Portfolio simulation

Each relation has an accountable role, record grain, lifecycle, retention rule and parent relations in the [table-level catalog](data-lifecycle.json). The [schema dictionary](schema-v1.json) gives declared types, required fields, defaults, unique keys, checks and foreign keys. Business transitions are additionally guarded by authenticated operations. The [relationship diagram](entity-relationships.md) shows the paths from contract to release and from accepted work to the ledger.

| Record boundary | Applied rule | How to inspect it |
|---|---|---|
| Work and review | A correction creates a distinct attempt. Earlier payloads, independent votes and reviewed source evidence stay available to authorized roles. | [Corrected task with evidence and two reviews](../evidence/browser/financial-impact.json) |
| Project and contracts | Edits create signed, draft or superseded versions. Effective dates scope membership and rate history. Rubrics bind decisions to the applicable version. | [Version and rubric tests](../tests/test_briefs.py) |
| Dataset and finance | A frozen release keeps its original membership and file bytes. Later corrections create linked versions. Approved expenses, settlements and reversals retain their original source keys. | [Package readback](../evidence/browser/consumer.json) · [Finance reconciliation](../tests/test_finance.py) |
| Access | Session expiry uses real UTC. Successful sign-in purges expired sessions. A new sign-in also clears expired five-minute failure buckets. Logout revokes that session immediately. | [Retention and isolation checks](../tests/test_stewardship.py) |
| Consent and research | Withdrawal immediately removes access to the sample and flags affected releases. The private local history keeps the withdrawal, source lineage and remediation decision. | [Three-session recording workflow](../evidence/browser/language.json) |
| Storage boundary | An authorized named reset restores the namespace's operating database from its original fixture. Other namespaces, explicit backups and generated files on disk have independent lifetimes. The operator owns the backup or artifact directory and controls its disposal. | [Backup and reset runbook](operations.md) |

The frozen economic clock governs due times, observation windows and business events. System audit timestamps, session expiration and actual benchmark timings use the real clock. The underlying records store UTC times or explicitly documented UTC dates. Financial amounts use integer USD cents. [Clock and money conventions](architecture.md)

Run `python3 scripts/schema_dictionary.py` in the project environment and then `python3 scripts/data_lifecycle.py` after a migration. The catalog generator rejects any new table without an explicit custodian and lifecycle. The local reset behavior and session checks are verified on disposable fixtures. A shared deployment needs its own approved legal schedule for backups, operational history and participant media.
