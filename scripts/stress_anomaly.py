"""Measure a transparent rules scan on every generated attempt in an isolated namespace."""
import argparse
import json
import math
import platform
import random
import sqlite3
import sys
import time
from contextlib import closing
from pathlib import Path
try:
    import resource
except ImportError:
    resource=None
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from atlas.world import LABEL,truth_path

def scan(path,sample_size=1000):
    started=time.perf_counter()
    with closing(sqlite3.connect(path.resolve().as_uri()+"?mode=ro",uri=True)) as db:
        db.row_factory=sqlite3.Row
        m=json.loads(db.execute("SELECT payload FROM world_manifest WHERE id=1").fetchone()[0])
        protected=Path(truth_path(db))
        db.execute("ATTACH DATABASE ? AS evaluation",(protected.resolve().as_uri()+"?mode=ro",))
        # Compute the decision from evidence-only columns; attach the held-out label only for scoring.
        rows=[dict(r) for r in db.execute("""WITH scored AS (
             SELECT id,CASE WHEN trim(evidence)='' THEN 1 ELSE 0 END flagged FROM attempts)
             SELECT scored.flagged AS flagged,t.defective,count(*) n FROM scored JOIN evaluation.truth t
             ON t.attempt_id=scored.id GROUP BY scored.flagged,t.defective ORDER BY 1,2""")]
        confusion={(r["flagged"],r["defective"]):r["n"] for r in rows}
        tp,fp,fn,tn=[confusion.get(k,0) for k in ((1,1),(1,0),(0,1),(0,0))]
        n=tp+fp+fn+tn
        if n!=m["config"]["volume"]:
            raise ValueError("Scored census and signed population differ")
        sample=random.Random(713).sample(range(1,n+1),min(n,sample_size))
        found=0
        for i in range(0,len(sample),500):
            block=sample[i:i+500]
            found+=db.execute("SELECT sum(defective) FROM evaluation.truth WHERE attempt_id IN ("+",".join("?" for _ in block)+")",block).fetchone()[0]
        p=found/len(sample);z=1.959963984540054;ns=len(sample)
        center=(p+z*z/(2*ns))/(1+z*z/ns)
        half=z*math.sqrt(p*(1-p)/ns+z*z/(4*ns*ns))/(1+z*z/ns)
        slow=db.execute("""SELECT count(*) n,sum(t.defective=0) correct FROM attempts a JOIN evaluation.truth t ON t.attempt_id=a.id
                            WHERE a.active_minutes>=60""").fetchone()
        elapsed=time.perf_counter()-started
        rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss if resource else None
        return {"label":LABEL,"method":"Offline complete-population scan; flag a missing source, then compare to restricted injected correctness. No model fitting.",
                "generator":m["config"],"population":n,"missing_source":tp+fp,
                "confusion":{"true_positive":tp,"false_positive":fp,"false_negative":fn,"true_negative":tn},
                "precision":tp/(tp+fp) if tp+fp else None,"recall":tp/(tp+fn) if tp+fn else None,
                "long_handling_comparison":{"threshold_minutes":60,"attempts":slow["n"],"synthetically_correct":slow["correct"]},
                "independent_sample":{"seed":713,"design":"Simple random sample of attempt IDs without replacement. Separate from release eligibility.",
                  "n":ns,"observed_defects":found,"fraction":p,"wilson_two_sided_95":[center-half,center+half]},
                "elapsed_seconds":round(elapsed,3),"peak_rss_bytes":(rss if sys.platform=="darwin" else 1024*rss) if rss else None,
                "python":platform.python_version(),"sqlite":sqlite3.sqlite_version,
                "limits":"Synthetic correctness and source completeness differ. Slow handling alone is not an adverse decision criterion. No real-world model performance or production savings is inferred."}

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("db",type=Path)
    p.add_argument("--report",type=Path,default=ROOT/"evidence/world/stress-anomaly.json")
    a=p.parse_args()
    report=scan(a.db)
    a.report.parent.mkdir(parents=True,exist_ok=True)
    a.report.write_text(json.dumps(report,indent=2)+"\n")
    print("Scored",report["population"],"attempts in",report["elapsed_seconds"],"seconds.")
