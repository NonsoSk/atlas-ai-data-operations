"""Run the evidence editor in an isolated native Atlas, verify browser writes independently, then stop it."""
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time
from urllib.request import urlopen

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))


def main():
    with tempfile.TemporaryDirectory(prefix="atlas-annotation-") as tmp:
        os.environ["ATLAS_DATA_DIR"]=tmp
        from atlas.runtime import prepare
        from atlas.world import connect
        from atlas.workflows import create_task,task_action
        from atlas.research.common import LABEL,emit
        from atlas.op_common import clock,shift
        folder=prepare("annotation-demo")
        c=connect(folder/"atlas.sqlite")
        def actor(role):
            return dict(c.execute("SELECT id,role FROM users WHERE role=? ORDER BY id LIMIT 1",(role,)).fetchone())
        ids={}
        for mode in ("image regions","audio segments","screen actions","evidence spans","pairwise preference","scoring rubric","chart QA","text classification"):
            owner=actor("contributor")
            task=create_task(c,actor("lead"),1,{"title":"Audit trial "+mode,"kind":mode,"domain_id":1,"owner_id":owner["id"],"due_at":shift(clock(c),days=2)})
            a=task_action(c,owner,1,{"record_id":task["id"],"version":1,"answer":"Check receipt","evidence":"Reference rows 1 and 2",
                "tool":"annotation","active_minutes":8},"submit")
            ids[mode]=a["attempt_id"]
        c.commit()
        with socket.socket() as s:
            s.bind(("127.0.0.1",0));port=s.getsockname()[1]
        origin=f"http://127.0.0.1:{port}"
        srv=subprocess.Popen([sys.executable,"atlasctl.py","serve","--name","annotation-demo","--port",str(port),"--local-demo"],cwd=ROOT,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        try:
            for _ in range(100):
                try:
                    with urlopen(origin+"/api/health",timeout=.5) as r:
                        if r.status==200:break
                except OSError:time.sleep(.1)
            else:raise RuntimeError("Temporary verification service failed readiness")
            subprocess.run(["node","scripts/annotation-browser.mjs"],cwd=ROOT,check=True,env={**os.environ,
                "ATLAS_ANNOTATION_URL":origin,"ATLAS_ANNOTATION_CASES":json.dumps(ids)})
            records=[]
            for mode,aid in ids.items():
                r=c.execute("SELECT reference,value_json,confidence FROM op_annotations WHERE attempt_id=? AND kind=?",(aid,mode)).fetchone()
                assert r,mode
                payload=json.loads(json.loads(r["value_json"]))
                assert payload["rationale"]=="Check the source before accepting."
                assert r["confidence"]==.75
                records.append(dict(mode=mode,reference=r["reference"],source=payload.get("source_file")))
            assert c.execute("SELECT count(*) FROM op_disputes WHERE attempt_id=? AND status='open'",(ids["pairwise preference"],)).fetchone()[0]==1
            assert c.execute("SELECT count(*) FROM reviews WHERE attempt_id=? AND decision='abstain'",(ids["scoring rubric"],)).fetchone()[0]==1
            emit(ROOT/"evidence/research/annotations.json",dict(label=LABEL,verified=records,blinded_pairwise_order_stable=True,local_draft_recovered=True,
                    expert_dispute_persisted=True,abstention_persisted=True))
            print("Eight evidence types persisted. Expert escalation, abstention and draft recovery verified.")
        finally:
            srv.terminate()
            try:srv.wait(timeout=5)
            except subprocess.TimeoutExpired:srv.kill();srv.wait()
            c.close()

if __name__=="__main__": main()
