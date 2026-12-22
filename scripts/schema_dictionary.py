"""Generate data dictionary for the native schema from a fresh migrated database."""
import json
import sys
import tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from atlas.world import connect,init_db
from atlas.op_seed import init_ops
from atlas.jobs import init_jobs
from atlas.briefs import init_briefs
from atlas.snapshots import init_snapshots
from atlas.research.common import init_research

GRAIN={
    "op_language_export_consents":"One recorded client delivery and transfer grant per speaker and consent version",
    "op_linguistic_qualifications":"One human-documented reviewer qualification by project, reviewer, language and dialect",
    "op_participant_collections":"One registration identifying a future participant collection with independent language review",
    "alembic_version":"One applied transactional schema head per operating database",
    "op_blind_assignments":"One time-bounded independent reviewer reservation for an attempt",
    "world_schedule":"One scheduled contributor or reviewer interval in the chronological generator",
    "op_enrollment_workers":"One provisioned worker identity linked to a candidate enrollment",
    "clients":"One fictional buying organization", "domains":"One professional domain", "projects":"One engagement under a client contract",
    "users":"One fictional identity with one primary role", "work_items":"One distinct task, across all corrections and reviews",
    "attempts":"One immutable submission payload for a task revision; verdict can evolve", "reviews":"One independent review by one reviewer on an attempt",
    "ledger":"One economic posting with a unique source key and nonnegative USD cents", "payments":"One simulated cash settlement for a beneficiary",
    "world_settlements":"One allocated earned posting per payment", "world_deliveries":"One historical delivery and optional client decision per task",
    "world_templates":"One domain-specific task template and source modality", "world_workers":"One worker availability/qualification profile",
    "world_rates":"One effective-dated USD rate per worker", "world_calendar":"One day in the generator window",
    "world_quotas":"One contractual domain target per project", "world_manifest":"One immutable simulated baseline sign-off per namespace",
    "world_seed_log":"One resumable generator stage","world_meta":"One namespace setting","world_migrations":"One applied schema revision",
    "op_accounts":"One local login for a demo subject","op_sessions":"One expiring local session","op_members":"One user-project membership",
    "op_login_fail":"One failed-login bucket","op_events":"One append-only action with economic and system times","op_requests":"One idempotent request by owner",
    "op_briefs":"One revision of project requirements","op_changes":"One change with alternatives and decision","op_versions":"One versioned schema/guideline/rubric bundle",
    "op_training":"One assignment to train a worker on a version","op_notes":"One internal note on a resource","op_milestones":"One project milestone with optional predecessor",
    "op_quotas":"One active domain target per project","op_skills":"One qualification per user and domain","op_enrollments":"One candidate intake and progression",
    "op_incidents":"One incident with owner and client update cutoff","op_actions":"One corrective action","op_subscriptions":"One project/resource subscription",
    "op_saved_views":"One named persisted filter set per project/user","op_task_meta":"One interactive task source specification","op_drafts":"One saved task draft per author",
    "op_annotations":"One evidence-linked annotation","op_findings":"One validation finding with disposition","op_disputes":"One dispute or appeal on an attempt",
    "op_releases":"One frozen version of a sandbox release","op_items":"One frozen task/attempt per release and its audit/client decision",
    "op_speakers":"One synthetic consent subject","op_samples":"One source sample per subject","op_sample_releases":"One inclusion of a sample in a versioned release",
    "op_withdrawals":"One remediation record for an affected subject/release","op_client_billing":"One billable accepted distinct task",
    "op_attachments":"One original validated attachment","app_jobs":"One durable tenant- and owner-scoped job",
    "research_runs":"One scenario, benchmark, or evidence-backed model run","research_risk":"One scored attempt","research_bands":"One project routing threshold set",
    "research_dispositions":"One human disposition for a scored attempt"}
GRAIN.update({
    "world_schedule":"One capacity-constrained contributor or reviewer interval in a chronological v3 history",
    "organizations":"One operator or client legal organization, with an optional parent",
    "organization_memberships":"One dated organizational role for a worker or client",
    "teams":"One named team in an organization",
    "team_memberships":"One dated team assignment of an organization member",
    "contracts":"One project agreement between the client and operating organizations",
    "contract_statements":"One dated signed or draft brief version attached to its project agreement",
    "rubric_dimensions":"One weighted evaluation dimension within a project rubric revision",
    "rubric_anchors":"One rating anchor and criterion for a rubric dimension and score",
    "event_organizations":"One recorded organization for the actor of an audit event",
    "brief_packages":"One assigned testable requirement of a brief revision",
    "dashboard_snapshots":"One checksummed set of scoped metrics at a recorded economic and system time",
    "dataset_previews":"One operator-private draft import or accepted-work snapshot preview",
    "dataset_versions":"One immutable candidate dataset revision",
    "dataset_members":"One immutable record in a candidate version with source, lineage and split",
    "dataset_quarantine":"One rejected input row with its validation reason per candidate version",
    "dataset_release_links":"One checksummed handoff from a candidate version to an audited release workflow",
    "op_adjudications":"One immutable independent expert ruling on a dispute",
    "op_milestone_sharing":"One client visibility authorization for a milestone version",
    "op_notifications":"One persisted in-app notice for a project member",
    "research_ratings":"One blinded human score per evaluator and recorded trace",
    "research_requests":"One idempotent request for a research action by actor",
    "research_trace_authors":"One author identity pinned to a trace to enforce independent rating",
    "finance_requests":"One adjustment awaiting independent authorization",
    "finance_invoice_lines":"One invoice allocation to an earned ledger posting",
    "finance_invoices":"One immutable simulated invoice PDF and its checksum",
    "finance_receipts":"One recorded settlement per invoice",
    "finance_reversals":"One authorized reversal against a source posting",
    "op_attempt_contract":"One pinned contract revision per submission attempt",
    "op_assessments":"One blinded workforce assessment round",
    "op_qualifications":"One project/domain worker qualification and reason",
    "op_shifts":"One dated worker availability shift",
    "op_imports":"One previewed or accepted import batch fingerprint",
    "plan_sprints":"One project sprint with goal, dates and owner",
    "plan_sprint_items":"One task assigned to a dated sprint",
    "plan_risks":"One owned project risk with probability, impact and response",
    "op_audio":"One validated synthetic or consented audio recording",
    "op_language_reviews":"One independent language review",
    "op_language_lineage":"One sample dependency between language revisions",
    "op_language_decisions":"One language adjudication decision",
    "op_segments":"One timestamped annotation within a recording",
    "op_speaker_permissions":"One scoped consent decision per speaker",

})
def main():
    from atlas.schema_upgrade import upgrade
    with tempfile.TemporaryDirectory(prefix="atlas-dictionary-") as temp:
        path=Path(temp)/"schema.sqlite"
        upgrade(path)
        db=connect(":memory:")
        source=connect(path)
        source.backup(db)
        source.close()
    init_jobs(db);init_research(db);init_briefs(db);init_snapshots(db)
    entries={}
    text=["# Atlas data dictionary","","Synthetic data • Portfolio simulation","",
          "The dictionary below is generated from the runnable migrations and service schemas. The JSON companion records column types, nullability, defaults, keys, references, constraints and indexes. Internal role and project membership govern ownership. IDs are integers unless the schema declares otherwise. UTC economic event time is stored separately from actual audit time; financial amounts are whole USD cents.","",
          "The [lifecycle catalog](data-lifecycle.json) gives an accountable role, retention and lifecycle for each relation. [Stewardship and evidence](data-stewardship.md) explains the local reset and consent boundaries.","",
          "A task is the unit of accepted volume. Attempts preserve correction history. Reviewers and payments each have one-to-many relationships to the underlying work. Financial summaries aggregate signed business meanings at ledger grain before joining counts.","",
          "| Relation | Record grain | Primary key | References |","|---|---|---|---|"]
    schemas=[]
    for name,ddl in db.execute("SELECT name,sql FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"):
        cols=[dict(r) for r in db.execute(f'PRAGMA table_info("{name}")')]
        fks=[dict(r) for r in db.execute(f'PRAGMA foreign_key_list("{name}")')]
        indices=[dict(r) for r in db.execute(f'PRAGMA index_list("{name}")')]
        key=", ".join(x["name"] for x in sorted(cols,key=lambda x:x["pk"]) if x["pk"])
        refs=", ".join(sorted({x["table"] for x in fks}))
        entries[name]=dict(grain=GRAIN.get(name,name.replace("_"," ")),schema=ddl,columns=cols,foreign_keys=fks,indexes=indices)
        text.append(f'| `{name}` | {entries[name]["grain"]} | {key} | {refs or "—"} |')
        schemas.append(ddl+";")
    text.extend(["","## Record retention","",
        "The signed baseline is preserved separately from the interactive namespace. Store originals, review decisions, ledger postings and immutable packages for the local project lifetime. A user's reset restores the disposable copy. Session rows cease to authorize access at expiry. Consent withdrawal blocks future collection exports and records prior releases requiring remediation. The protected evaluation companion and local credentials are excluded from client downloads. Production retention periods and organizational identity policy require a separate deployment decision.","",
        "The source generator's configuration, example records and checksums are in the engineering sample and world receipts. No instructor labels appear in either artifact."])
    (ROOT/"docs/data-dictionary.md").write_text("\n".join(text)+"\n")
    (ROOT/"docs/schema-v1.json").write_text(json.dumps(entries,indent=2)+"\n")
    print(f"Documented {len(entries)} tables")
if __name__=="__main__":main()
