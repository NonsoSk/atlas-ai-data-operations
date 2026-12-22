"""Publish local data stewardship rules against the actual migrated table inventory."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# The local fixture resets to a known baseline. Records with a shorter useful
# lifetime have a more specific rule below.
FAMILIES = [
    ("Identity and access", "Administrator", "Provision membership, apply effective dates and enforce project or tenant scope.",
     "clients organizations organization_memberships teams team_memberships users op_members op_accounts op_login_fail op_sessions"),
    ("Project and contract", "Project lead and client approver", "Draft, approve or supersede the version. Track changes and signed requirements under the owning project.",
     "projects contracts contract_statements brief_packages op_briefs op_changes op_versions rubric_anchors rubric_dimensions op_quotas world_quotas op_milestones op_milestone_sharing plan_sprints plan_sprint_items plan_risks"),
    ("Workforce", "Operations manager", "Enroll, assess and qualify by domain. Effective shifts and rates govern assignments through the economic cutoff.",
     "op_assessments op_enrollments op_enrollment_workers op_qualifications op_shifts op_skills op_training world_workers world_rates world_schedule"),
    ("Production and review", "Project lead, contributor, reviewer and expert within scope", "Create and assign work, submit a version, record independent decisions and resolve or return for correction. Retain earlier submissions and votes.",
     "domains work_items attempts reviews op_drafts op_task_meta op_annotations op_adjudications op_attachments op_attempt_contract op_disputes op_blind_assignments world_templates"),
    ("Quality and incidents", "QA analyst and accountable lead", "Open an evidence-backed finding or incident, assign corrective work, verify closure and preserve decisions or reopen.",
     "op_actions op_findings op_incidents op_notes op_notifications op_subscriptions"),
    ("Dataset delivery", "Project lead, QA auditor and authorized client", "Preview, quarantine and version candidates. Freeze membership, audit the predeclared selection, publish eligible bytes and record client decisions. Corrections create linked versions.",
     "dataset_members dataset_previews dataset_quarantine dataset_versions dataset_release_links op_imports op_releases op_items world_deliveries"),
    ("Language collection", "Participant within project, QA reviewer and independent expert", "Record consent and purpose, segment or revise the source, review independently, adjudicate and gate access on current consent.",
     "op_audio op_language_decisions op_language_export_consents op_linguistic_qualifications op_participant_collections op_language_lineage op_language_reviews op_sample_releases op_samples op_segments op_speaker_permissions op_speakers op_withdrawals"),
    ("Finance", "Finance approver", "Post integer minor units at source grain. Record settlement, reversing entry or correction against the original event. Issued invoices have immutable bytes.",
     "finance_invoice_lines finance_invoices finance_receipts finance_requests finance_reversals ledger op_client_billing payments world_settlements"),
    ("Research and reporting", "Authorized analyst, finance planner or trace evaluator", "Save input configuration and result, compare versions and record human dispositions. Frozen metric snapshots preserve their observation cutoff.",
     "dashboard_snapshots op_saved_views research_bands research_dispositions research_ratings research_risk research_runs research_trace_authors"),
    ("Audit and execution", "Administrator and originating actor", "Persist request ownership, execution state, provenance and event history. Retry only within the original identity and scope.",
     "alembic_version app_jobs event_organizations op_events op_requests research_requests world_calendar world_manifest world_meta world_migrations world_seed_log"),
]
OVERRIDES = {
    "op_sessions": "Expires after eight real hours. Logout removes the session immediately. Successful sign-in reclaims all expired session records.",
    "op_login_fail": "Five-minute real-time rate window. Later sign-in clears expired buckets. Successful sign-in removes the subject's bucket.",
    "op_drafts": "Keep the latest saved draft per task and author. Ownership, lease and revision checks control restoration. Reset restores fixture drafts.",
    "op_speakers": "Withdrawal revokes access and future inclusion. Preserve the consent and withdrawal decisions through the namespace lifetime.",
    "op_releases": "Retain frozen membership, original published bytes and revisions through namespace lifetime. A withdrawal flags a prior release and blocks subsequent download.",
    "op_audio": "Withdrawal denies playback and future exports. Keep historical synthetic bytes inside the private namespace or private backup pending reset.",
    "op_blind_assignments": "Two-hour reservation expires on economic or real UTC time, or ends on release or vote. Retain claim history within the namespace.",
}
DEFAULT = "Retain within this disposable namespace until its verified reset to the signed baseline. A separately created private backup has its own operator-controlled lifetime."


def catalog(schema):
    records={}
    for family, owner, lifecycle, names in FAMILIES:
        for name in names.split():
            if name not in schema:
                continue
            if name in records:
                raise ValueError(f"Duplicate policy for {name}")
            definition=schema[name]
            records[name] = {"family":family, "custodian":owner, "grain":definition["grain"],
                             "lifecycle":lifecycle, "retention":OVERRIDES.get(name,DEFAULT),
                             "references":sorted({key["table"] for key in definition["foreign_keys"]})}
    missing = set(schema)-records.keys()
    if missing:
        raise ValueError("Tables without an explicit lifecycle and custodian: "+", ".join(sorted(missing)))
    return records


def main():
    schema=json.loads((ROOT/"docs/schema-v1.json").read_text())
    records=catalog(schema)
    (ROOT/"docs/data-lifecycle.json").write_text(json.dumps(records,indent=2,sort_keys=True)+"\n")
    print(f"Validated custodians, lifecycle and retention rules for {len(records)} relations.")


if __name__=="__main__":
    main()
