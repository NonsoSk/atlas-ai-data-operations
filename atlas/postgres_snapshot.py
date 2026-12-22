"""Versioned, transactionally consistent SQLite-to-PostgreSQL analytical snapshot."""
import hashlib
import os
import re
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path

# Explicitly exported relations. Login material, sessions, lease tokens, drafts,
# instructor truth, unsent drafts and blinded qualification keys are never read.
TABLES = """
clients domains users projects world_calendar world_quotas world_workers world_rates world_templates
work_items attempts reviews ledger payments world_settlements world_deliveries world_manifest world_meta world_schedule
op_actions op_annotations op_attempt_contract op_attachments op_briefs op_changes op_client_billing op_disputes
op_enrollments op_events op_findings op_imports op_incidents op_items op_members op_milestones op_notes op_qualifications
op_quotas op_releases op_sample_releases op_samples op_shifts op_skills op_speakers op_task_meta op_training
op_versions op_withdrawals finance_invoice_lines finance_invoices finance_receipts finance_requests finance_reversals
plan_sprints plan_sprint_items plan_risks research_bands research_dispositions research_risk research_runs
research_trace_authors research_ratings organizations organization_memberships teams team_memberships
contracts contract_statements rubric_dimensions rubric_anchors event_organizations dashboard_snapshots brief_packages
dataset_versions dataset_members dataset_quarantine dataset_release_links op_adjudications op_notifications
op_milestone_sharing op_speaker_permissions op_language_reviews op_language_lineage op_language_decisions op_segments
""".split()
SCHEMA = "atlas_snapshot_v1"


def ident(value):
    if not re.fullmatch(r"[a-z_][a-z_0-9]*", value):
        raise ValueError("Unsupported schema identifier")
    return '"'+value+'"'


def copy_field(value):
    if value is None:
        return r"\N"
    if isinstance(value, bytes):
        return r"\\x"+value.hex()
    return str(value).replace("\\", r"\\").replace("\t", r"\t").replace("\r", r"\r").replace("\n", r"\n")


def pgtype(column):
    name, native = column["name"],column["type"].upper()
    if native == "TEXT" and name.endswith("_at"):
        return "timestamptz"
    return {"TEXT":"text", "INTEGER":"bigint", "REAL":"double precision", "BLOB":"bytea"}[native]


def fingerprint(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream,"sha256").hexdigest()


def projection(name, columns, has_purpose_grants=True):
    from .language_consent import GRANT
    consent=GRANT if has_purpose_grants else "0"
    names=[ident(c["name"]) for c in columns]
    predicate=""
    granted="""SELECT s.id FROM op_samples s JOIN op_speakers v ON v.id=s.speaker_id
               WHERE s.project_id=v.project_id AND s.status='verified' AND v.consent_status='active' AND """+consent
    if name=="op_samples":
        predicate=f" WHERE id IN ({granted})"
    elif name in ("op_sample_releases","op_language_reviews","op_language_decisions","op_segments","op_language_lineage"):
        predicate=f" WHERE sample_id IN ({granted})"
        if name=="op_language_lineage":
            predicate+=f" AND (parent_id IS NULL OR parent_id IN ({granted}))"
    elif name=="dataset_members":
        predicate=""" WHERE json_extract(lineage,'$.sample_id') IS NULL OR EXISTS(
            SELECT 1 FROM op_samples s JOIN op_speakers v ON v.id=s.speaker_id JOIN dataset_versions d ON d.id=dataset_members.version_id
            WHERE s.id=json_extract(lineage,'$.sample_id') AND v.id=json_extract(lineage,'$.speaker_id')
              AND s.project_id=d.project_id AND v.project_id=d.project_id AND s.status='verified' AND v.consent_status='active'
              AND v.consent_version=json_extract(lineage,'$.consent_version') AND """+consent+")"
    elif name=="op_releases":
        # Frozen archives and embedded manifests can both include restricted text or audio.
        has_audio="EXISTS(SELECT 1 FROM op_sample_releases l WHERE l.release_id=op_releases.id) OR json_array_length(manifest,'$.samples')>0"
        names=[f"CASE WHEN {has_audio} THEN NULL ELSE package END" if k=='"package"' else
               f"CASE WHEN {has_audio} THEN json_set(manifest,'$.samples',json('[]')) ELSE manifest END" if k=='"manifest"' else k for k in names]
    elif name=="op_speakers":
        names=[f"CASE WHEN id IN (SELECT v.id FROM op_speakers v WHERE v.consent_status='active' AND {consent}) THEN {k} ELSE '[withheld]' END"
               if k in ('"alias"','"language"','"dialect"','"purpose"') else k for k in names]
    elif name=="op_speaker_permissions":
        names=["CASE WHEN coverage_opt_in=1 AND speaker_id IN (SELECT id FROM op_speakers WHERE consent_status='active') THEN coverage_group END"
               if k=='"coverage_group"' else k for k in names]
    return ",".join(names),predicate


def export(db_path, path):
    path = Path(path)
    path.parent.mkdir(parents=True,exist_ok=True)
    if path.exists():
        raise FileExistsError(f"Output exists. Choose a new snapshot file: {path}")
    db_path = Path(db_path).resolve()
    receipt = {"schema":SCHEMA,"row_counts":{},"source":db_path.name}
    handle = tempfile.NamedTemporaryFile(dir=path.parent,mode="w",encoding="utf8",newline="\n",delete=False)
    temporary = Path(handle.name)
    try:
        with handle as out, closing(sqlite3.connect(db_path.as_uri()+"?mode=ro",uri=True)) as db:
            db.row_factory=sqlite3.Row
            db.execute("BEGIN")
            available={r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if not {"work_items","attempts","ledger","world_manifest"}<=available:
                raise ValueError("Source must be a migrated Atlas namespace")
            chosen=[t for t in TABLES if t in available]
            out.write("-- Synthetic data • Portfolio simulation\n")
            out.write("\\set ON_ERROR_STOP on\nBEGIN;\nSET LOCAL TIME ZONE 'UTC';\n")
            out.write(f"CREATE SCHEMA {SCHEMA};\nSET LOCAL search_path={SCHEMA},pg_catalog;\n")
            foreign=[]
            indexes=[]
            for name in chosen:
                table=ident(name)
                columns=list(db.execute(f"PRAGMA table_info({table})"))
                key=[ident(c["name"]) for c in sorted(columns,key=lambda c:c["pk"]) if c["pk"]]
                definitions=[ident(c["name"])+" "+pgtype(c)+(" NOT NULL" if c["notnull"] or c["pk"] else "") for c in columns]
                if key:
                    definitions.append("PRIMARY KEY ("+",".join(key)+")")
                for index in db.execute(f"PRAGMA index_list({table})"):
                    if index["origin"]=="pk" or index["partial"]:
                        continue
                    names=[ident(x["name"]) for x in db.execute(f"PRAGMA index_info({ident(index['name'])})")]
                    if index["unique"]:
                        definitions.append("UNIQUE ("+",".join(names)+")")
                    elif names:
                        indexes.append(f"CREATE INDEX ON {table} ({','.join(names)});")
                out.write(f"CREATE TABLE {table} ("+", ".join(definitions)+");\n")
                names=",".join(ident(c["name"]) for c in columns)
                out.write(f"COPY {table} ({names}) FROM STDIN;\n")
                order=" ORDER BY "+",".join(key) if key else ""
                count=0
                selection,predicate=projection(name,columns,"op_language_export_consents" in available)
                for row in db.execute(f"SELECT {selection} FROM {table}"+predicate+order):
                    out.write("\t".join(copy_field(v) for v in row)+"\n")
                    count+=1
                out.write("\\.\n")
                receipt["row_counts"][name]=count
                groups={}
                for fk in db.execute(f"PRAGMA foreign_key_list({table})"):
                    if fk["table"] in chosen:
                        groups.setdefault(fk["id"],[]).append(fk)
                for group in groups.values():
                    group.sort(key=lambda fk:fk["seq"])
                    keys=",".join(ident(f["from"]) for f in group)
                    refs="("+",".join(ident(f["to"]) for f in group)+")" if group[0]["to"] else ""
                    foreign.append(f"ALTER TABLE {table} ADD FOREIGN KEY ({keys}) REFERENCES {ident(group[0]['table'])}{refs};")
            out.write("\n".join(foreign+indexes)+"\n")
            if "finance_reversals" in chosen:
                out.write("""CREATE VIEW finance_net_ledger AS SELECT * FROM ledger UNION ALL
                    SELECT -l.id,l.project_id,l.task_id,l.attempt_id,r.actor_id,l.kind,-l.amount_cents,r.event_at,'reversal-'||l.source_key
                    FROM finance_reversals r JOIN ledger l ON l.id=r.ledger_id;\n""")
            out.write("COMMIT;\n")
            receipt["economic_totals"]=economics(db)
            if "op_samples" in chosen:
                receipt["withheld_language_samples"]=db.execute("SELECT count(*) FROM op_samples").fetchone()[0]-receipt["row_counts"]["op_samples"]
            if "dataset_members" in chosen:
                receipt["withheld_candidate_members"]=db.execute("SELECT count(*) FROM dataset_members").fetchone()[0]-receipt["row_counts"]["dataset_members"]
            receipt["foreign_keys"]=len(foreign)
            db.rollback()
        # Link atomically into a fresh destination; a simultaneous exporter cannot replace an existing file.
        os.link(temporary,path)
    finally:
        temporary.unlink(missing_ok=True)
    receipt.update(bytes=path.stat().st_size,sha256=fingerprint(path))
    return receipt


TOTALS = {
    "accepted_tasks": "SELECT count(*) FROM work_items WHERE status='accepted'",
    "reviewed_attempts":"SELECT count(DISTINCT attempt_id) FROM reviews",
    "gross_cost_cents": "SELECT coalesce(sum(amount_cents),0) FROM ledger WHERE kind='cost'",
    "gross_revenue_cents":"SELECT coalesce(sum(amount_cents),0) FROM ledger WHERE kind='revenue'",
    "cash_settled_cents":"SELECT coalesce(sum(amount_cents),0) FROM payments",
}

def economics(db):
    return {name:db.execute(query).fetchone()[0] for name,query in TOTALS.items()}
