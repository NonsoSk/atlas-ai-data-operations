"""Build and independently check a local source-grouped candidate split."""
import argparse
import json
import os
import sqlite3
import sys
import tempfile
from contextlib import closing
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from atlas.source_splits import build

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("source",type=Path);p.add_argument("destination",type=Path);p.add_argument("--report",required=True,type=Path);p.add_argument("--seed",type=int,default=42)
    a=p.parse_args()
    if a.destination.exists():p.error("Choose a new destination.")
    a.destination.parent.mkdir(parents=True,exist_ok=True)
    fd,name=tempfile.mkstemp(dir=a.destination.parent)
    os.close(fd);tmp=Path(name)
    try:
        with closing(sqlite3.connect(a.source.resolve().as_uri()+"?mode=ro",uri=True)) as src, closing(sqlite3.connect(tmp)) as dst:
            report=build(src,dst,a.seed)
        os.link(tmp,a.destination)
    finally:tmp.unlink(missing_ok=True)
    a.report.parent.mkdir(parents=True,exist_ok=True)
    a.report.write_text(json.dumps(report,indent=2)+"\n")
    print({k:report[k] for k in ("eligible_records","source_groups","naive_cross_split_groups","grouped_cross_split_groups","reassigned_records","split_counts")})
