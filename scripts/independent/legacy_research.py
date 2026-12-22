"""Exercise startup on a read-only copy of the actual originally stamped demo."""
import hashlib
import io
import json
import shutil
import sqlite3
import tempfile
import zipfile
from pathlib import Path
from atlas import runtime
from atlas.research import research_request
from atlas.research.common import save
from atlas.world import connect

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/"evidence/independent/research/post-fix/legacy-upgrade.json"


def fingerprint(path):
    with path.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()


def historical_rows(c):
    return {str(r["id"]):hashlib.sha256(r["result"].encode()).hexdigest() for r in
        c.execute("SELECT id,result FROM research_runs WHERE kind IN ('benchmark','training') ORDER BY id")}


def run():
    source=ROOT/"data/demo"
    with tempfile.TemporaryDirectory(prefix="atlas-original-stamped-demo-") as tmp:
        runtime.DATA=Path(tmp)
        dst=runtime.DATA/"demo"
        dst.mkdir()
        for n in ("atlas.sqlite","baseline.sqlite","atlas.sqlite.evaluation.sqlite","baseline.sqlite.evaluation.sqlite"):
            runtime.copy_db(source/n,dst/n)
        shutil.copyfile(source/"namespace.json",dst/"namespace.json")
        for name in ("models","seed-research"):
            shutil.copytree(source/name,dst/name)
        frozen={str(p.relative_to(dst)):fingerprint(p) for k in ("models","seed-research") for p in (dst/k).glob("*") if p.is_file()}
        with connect(dst/"atlas.sqlite") as c:
            initial=c.execute("select version_num from alembic_version").fetchone()[0]
            assert initial=="0002_scheduling", "Use the preserved original 0002 demo copy as source"
            before=historical_rows(c)
        runtime.prepare("demo",profile="demo")
        with connect(dst/"atlas.sqlite") as c:
            head=c.execute("select version_num from alembic_version").fetchone()[0]
            results=historical_rows(c)
            assert all(results.get(k)==v for k,v in before.items())
            assert all(fingerprint(dst/n)==v for n,v in frozen.items())
            overview=research_request(c,"lead",1,"overview",{})
            versions={kind:[r["name"] for r in overview[kind]] for kind in ("models","benchmarks")}
            assert versions=={"models":["quality-1.2","quality-1.1"],"benchmarks":["office-suite-2.0","office-suite-1.0"]}
            with zipfile.ZipFile(source/"seed-research/benchmark-replays.zip") as z:
                orig=json.loads(z.read("cases/0201/careful/trace.json"))
                original_prompt=json.loads(z.read("cases/0201/contract.json"))["prompt"]
            lead=c.execute("SELECT user_id FROM op_accounts WHERE login='lead'").fetchone()[0]
            reviewer=c.execute("SELECT user_id FROM op_accounts WHERE login='expert'").fetchone()[0]
            legacy=save(c,1,"trace","Case 201",{"agent":"careful"},orig)
            c.execute("INSERT INTO research_trace_authors VALUES(?,?)",(legacy,lead))
            replay=research_request(c,"lead",1,"replay",{"id":legacy})
            assert replay["run"]["suite_version"]=="office-suite-1.0" and replay["run"]["trace"]==orig["trace"]
            # Avoid historical preexisting trace assignments masking this targeted old-record check.
            c.execute("DELETE FROM research_trace_authors WHERE run_id<>?",(legacy,))
            blind=research_request(c,"expert",1,"blind_trace",{},actor_id=reviewer)
            assert blind["trace_id"]==legacy and blind["prompt"]==original_prompt and blind["workflow"] is None
            assert "success" not in blind
            rated=research_request(c,"expert",1,"rate_trace",{"trace_id":legacy,"rating":"pass","rationale":"Independent scripted workbook judgment."},actor_id=reviewer)
            assert rated["agrees_with_automated_check"]
        runtime.prepare("demo",profile="demo")
        with connect(dst/"atlas.sqlite") as c:assert historical_rows(c)==results
        return dict(original_head=initial,current_head=head,original_rows_preserved=len(before),
            preserved_artifacts={n:h for n,h in frozen.items()},versions=versions,repeat_prepare_unchanged=True,
            historical_replay_steps_and_rubric_match_archive=True,independent_rating_applied_to_original_contract=True)
if __name__=="__main__":
    OUT.write_text(json.dumps(run(),indent=2)+"\n")
    print(OUT)
