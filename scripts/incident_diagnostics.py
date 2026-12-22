"""Run fixed portfolio-composition and Northstar cohort comparisons on a named snapshot."""
import argparse
import json
import sqlite3
import sys
from contextlib import closing
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from atlas.world_diagnostics import diagnose
from atlas.world import LABEL
def narrative(run):
    lines=["# Investigating two changes in first-pass yield","",LABEL,"",
        f"The source snapshot contains {run['population']:,} attempts. This analysis compares the final observed first-pass outcome of tasks created in each UTC window.","",
        "The symmetric Kitagawa decomposition allocates the change in acceptance rate between changes in stratum proportions and changes in acceptance within each stratum. The calculation uses strata present in both comparison periods. Their weights sum to one separately within each period.",""]
    for case,title in (("portfolio_mix","Portfolio demand mix"),("northstar_juniper","Northstar Juniper pilot")):
        d=run[case]
        lines.extend(["## "+title,"",d["interpretation"],"",
            "| Creation window (UTC) | Start inclusive | End exclusive | Decided | First-pass accepted | Yield |",
            "|---|---|---|---:|---:|---:|"])
        for w in d["windows"]:
            pct=f"{w['rate']:.2%}" if w['rate'] is not None else "Insufficient data"
            lines.append(f"| {w['window']} | {w['start']} | {w['end_exclusive']} | {w['decided']:,} | {w['first_pass']:,} | {pct} |")
        x=d["decomposition"]
        if x:
            lines.extend(["",f"Stratifying by {d['stratification']} retained {x['reference_coverage']:.1%} of reference tasks and {x['alert_coverage']:.1%} of alert tasks. The common-support change was {x['common_support_pp']:+.2f} percentage points, comprising {x['composition_pp']:+.2f} points from the mix and {x['within_strata_pp']:+.2f} points from within-stratum yields."])
        if d["recovery_examples"]:
            e=d["recovery_examples"][0]
            lines.extend(["",f"Task {e['task_id']} in project {e['project_id']} contains a reviewer return on attempt {e['original_attempt_id']} and an approved correction on attempt {e['corrected_attempt_id']}. The original was submitted {e['original_at']}. The correction was submitted {e['corrected_at']}."])
        lines.extend(["",d["limitations"],""])
    lines.extend(["## Reproduce","",
        "Run the incident diagnostics script on the same signed profile. Its JSON records every matched stratum, both weights, the contribution terms, coverage, guideline counts, example task/attempt IDs and correction timestamps. The decomposition selects no hidden labels.",""])
    return "\n".join(lines)

if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("db",type=Path)
    ap.add_argument("--report",type=Path,default=ROOT/"evidence/world/full-incident-diagnostics.json")
    ap.add_argument("--markdown",type=Path)
    a=ap.parse_args()
    with closing(sqlite3.connect(a.db.resolve().as_uri()+"?mode=ro",uri=True)) as c:
        c.row_factory=sqlite3.Row
        ids=[r[0] for r in c.execute("SELECT id FROM projects ORDER BY id")]
        out={"label":LABEL,"population":c.execute("SELECT count(*) FROM attempts").fetchone()[0],
             "portfolio_mix":diagnose(c,"mix",ids),"northstar_juniper":diagnose(c,"within_cohort",[1])}
    a.report.parent.mkdir(parents=True,exist_ok=True)
    a.report.write_text(json.dumps(out,indent=2)+"\n")
    if a.markdown:
        a.markdown.parent.mkdir(parents=True,exist_ok=True)
        a.markdown.write_text(narrative(out),encoding="utf8")
    for name in ("portfolio_mix","northstar_juniper"):
        case=out[name]
        print(name,case["interpretation"],case["decomposition"],case["windows"])
