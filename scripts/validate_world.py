"""Run independent baseline validation; exits 1 on any invariant violation."""
import argparse
import json
import sys
import time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from atlas.world import connect
from atlas.world_validation import inspect_world,export_sample,verify_sample

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("db",type=Path)
    parser.add_argument("--export",type=Path)
    parser.add_argument("--report",type=Path)
    parser.add_argument("--baseline",action="store_true")
    opt=parser.parse_args()
    if not opt.db.is_file(): parser.error("Database does not exist.")
    db=connect(opt.db)
    t=time.perf_counter()
    report=inspect_world(db,baseline=opt.baseline)
    if opt.export:
        report["export"]=export_sample(db,opt.export)
        report["consumer_verified_rows"]=verify_sample(opt.export)
    report["elapsed_seconds"]=round(time.perf_counter()-t,3)
    if opt.report:
        opt.report.parent.mkdir(parents=True,exist_ok=True)
        opt.report.write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps({k:v for k,v in report.items() if k in ("passed","profile","elapsed_seconds","violations")},indent=2))
    sys.exit(0 if report["passed"] else 1)
