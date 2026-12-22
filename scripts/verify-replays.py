"""Independent archive consumer: recompute every score from packaged source and saved artifact bytes."""
from pathlib import Path
import io
import json
import sqlite3
import sys
import zipfile
from collections import Counter
from hashlib import sha256

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from scripts.replay_reference import load_orders
from atlas.research.benchmark import AGENTS,case,check
from atlas.research.common import LABEL,emit

def main():
    base=Path("reports/research")
    score=json.loads((base/"benchmark.json").read_text())
    outcome=Counter()
    contracts=[]
    saved=0
    steps=0
    with zipfile.ZipFile(base/"benchmark-replays.zip") as archive:
        assert archive.testzip() is None
        with sqlite3.connect(":memory:") as db:
            load_orders(db, archive)
            assert db.execute("SELECT count(DISTINCT case_id) FROM orders").fetchone()[0]==100
        for cid in range(1,1001):
            c=case(cid)
            spec=json.loads(archive.read(f"cases/{cid:04}/contract.json"))
            if score["suite_version"]=="office-suite-2.0":assert c==spec
            contracts.append(spec)
            for agent in AGENTS:
                key=f"cases/{cid:04}/{agent}/"
                r=json.loads(archive.read(key+"trace.json"))
                output=archive.read(key+r["artifact"]) if r["artifact"] else b""
                if output:
                    assert sha256(output).hexdigest()==r["sha256"]
                    saved+=1
                passed,reason=check(spec,r["trace"],r["artifact"],output,r["claim"])
                assert (passed,reason)==(r["success"],r["failure"])
                assert [t["step"] for t in r["trace"]]==list(range(1,1+len(r["trace"])))
                steps+=len(r["trace"])
                outcome[agent]+=passed
    fingerprint=sha256(json.dumps(contracts,sort_keys=True,separators=(",",":")).encode()).hexdigest()
    if score.get("case_fingerprint"):assert fingerprint==score["case_fingerprint"]
    assert {a:score["results"][a]["successes"] for a in AGENTS}==dict(outcome)
    emit("evidence/research/replay-verification.json",dict(label=LABEL,contracts=1000,trajectories=2000,saved_outputs=saved,steps=steps,
        successes=outcome,read_only_sql_case_count=100,archive_sha256=sha256((base/"benchmark-replays.zip").read_bytes()).hexdigest()))
    print(f"Recomputed 2,000 trajectories and verified {saved:,} saved outputs.")

if __name__=="__main__": main()
