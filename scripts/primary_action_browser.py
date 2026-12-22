"""Run the primary-form workflow on a disposable loopback-only SQLite namespace."""
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main():
    with tempfile.TemporaryDirectory(prefix="atlas-primary-forms-") as tmp:
        os.environ["ATLAS_DATA_DIR"] = tmp
        from atlas.runtime import prepare
        from atlas.world import connect
        folder = prepare("primary-actions", profile="demo")
        c = connect(folder / "atlas.sqlite")
        worker = c.execute("""SELECT u.id,u.language,u.cohort,w.skill_domain
            FROM users u JOIN world_workers w ON w.user_id=u.id
            WHERE u.role='contributor' ORDER BY u.id LIMIT 1""").fetchone()
        config = dict(worker)
        config["published_release"] = c.execute(
            "SELECT id FROM op_releases WHERE project_id=1 AND status='published' ORDER BY id LIMIT 1"
        ).fetchone()[0]
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        url = f"http://127.0.0.1:{port}"
        with tempfile.TemporaryFile() as log:
            srv = subprocess.Popen([sys.executable, "atlasctl.py", "serve", "--name", "primary-actions",
                                    "--local-demo", "--port", str(port)], cwd=ROOT, stdout=log, stderr=log)
            try:
                for _ in range(160):
                    if srv.poll() is not None:
                        raise RuntimeError("Temporary native server exited during startup")
                    try:
                        with urlopen(url + "/api/health", timeout=1) as response:
                            if response.status == 200:
                                break
                    except OSError:
                        time.sleep(.1)
                else:
                    raise RuntimeError("Temporary native server never reached readiness")
                result = Path(tmp) / "interaction.json"
                subprocess.run(["node", "scripts/primary-action-browser.mjs"], cwd=ROOT, check=True,
                    env={**os.environ, "ATLAS_PRIMARY_URL":url, "ATLAS_PRIMARY_CASE":json.dumps(config),
                         "ATLAS_PRIMARY_RESULT":str(result)})
                report = json.loads(result.read_text())
                assertions = {}
                for label, sql in {
                    "new milestone shared and completed":"""SELECT count(*) FROM op_milestones WHERE project_id=1
                        AND title='Browser handover' AND status='complete'""",
                    "corrective action verified":"""SELECT count(*) FROM op_actions WHERE title='Recheck source batch' AND status='verified'""",
                    "expense posted and reversed":"""SELECT count(*) FROM finance_requests WHERE status='reversed' AND reason='Browser expense request'""",
                    "invoice settled":"""SELECT count(*) FROM finance_receipts""",
                    "named metric snapshot saved":"""SELECT count(*) FROM dashboard_snapshots WHERE name='Browser frozen report'""",
                    "saved filter retained":"""SELECT count(*) FROM op_saved_views WHERE name='Browser selected cohort'""",
                    "planning task placed in new sprint":"""SELECT count(*) FROM plan_sprints s JOIN plan_sprint_items m ON m.sprint_id=s.id WHERE s.name='Browser evidence sprint'""",
                    "speaker consent withdrawn":"""SELECT count(*) FROM op_speakers WHERE alias='Browser form volunteer' AND consent_status='withdrawn'""",
                    "signed client brief retained":"""SELECT count(*) FROM op_briefs WHERE project_id=1
                        AND status='approved' AND json_extract(content,'$.input_examples')='Use a synthetic invoice and its signed range.'""",
                    "independent expert language disposition retained":"""SELECT count(*) FROM op_language_decisions d
                        JOIN op_samples s ON s.id=d.sample_id AND s.status='verified'
                        WHERE d.evidence='Independently confirmed the labeled tone interval.' AND
                        NOT EXISTS(SELECT 1 FROM op_language_reviews v WHERE v.sample_id=s.id AND v.user_id=d.expert_id)""",
                    "downloadable background report reached terminal state":"""SELECT count(*) FROM app_jobs WHERE kind='report' AND status='complete'""",
                    "clock advanced by administrator":"""SELECT count(*) FROM op_events WHERE action='advance' AND role='admin'""",
                }.items():
                    n = c.execute(sql).fetchone()[0]
                    assert n > 0, label
                    assertions[label] = n
                report["independent_persistence_checks"] = assertions
                from atlas.op_catalog import CAT
                expected = {slug+"/"+a["id"] for slug,actions in CAT.items() for a in actions}
                existing=json.loads((ROOT/"evidence/browser/interaction.json").read_text())
                other={v.removeprefix("Browser form ") for v in existing["marks"] if v.startswith("Browser form ")}
                annotations=json.loads((ROOT/"evidence/research/annotations.json").read_text())
                if len(annotations["verified"])==8:
                    other.update(["review/annotate","review/escalate"])
                observed={v["action"] for v in report["successful_submissions"]}
                report["transactional_catalog"]={"total":len(expected),"directly_observed_here":sorted(expected & observed),
                    "also_observed_in_core_and_annotation_browser_suites": sorted((expected & other)-observed),
                    "not_observed_in_these_three_suites":sorted(expected-(observed|other))}
                drill=report["dashboard_drill"]
                matches=[row[0] for row in c.execute(
                    "SELECT w.id FROM work_items w JOIN users u ON u.id=w.owner_id WHERE w.project_id=1 AND w.status='accepted'"
                    " AND w.cohort='Juniper' AND w.domain_id=6 AND w.guideline_version=1 AND u.language='en' ORDER BY w.created_at DESC,w.id"
                )]
                assert len(matches)==drill["matching_total"] and matches[:25]==drill["matched_task_ids"]
                action=c.execute("SELECT id,owner_id,status FROM op_actions WHERE title=? AND incident_id=? AND project_id=?",
                                 (drill["action_title"],drill["incident_id"],drill["project_id"])).fetchone()
                assert action and action["status"]=="assigned"
                drill["saved_action"]=dict(action)
                drill["matched_independent_sql"]=True
                receipt_dir=Path(os.environ.get("ATLAS_PRIMARY_RECEIPT_DIR",ROOT/"evidence/browser"))
                receipt_dir.mkdir(parents=True,exist_ok=True)
                (receipt_dir/"dashboard-drill.json").write_text(json.dumps(drill,indent=2)+"\n")
                target=receipt_dir/"primary-actions.json"
                target.write_text(json.dumps(report,indent=2)+"\n")
                print(f"{len(observed)} distinct actions. {len(assertions)} independent database checks. {target}")
            finally:
                srv.terminate()
                srv.wait(timeout=8)
                c.close()

if __name__=="__main__":
    main()
