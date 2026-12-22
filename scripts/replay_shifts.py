import argparse
import json
import os
import sqlite3
import sys
import tempfile
import time
from contextlib import closing
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from atlas.shift_replay import replay
if __name__=="__main__":
    p=argparse.ArgumentParser(description="Materialize a capacity-limited synthetic staffing alternative without editing the source.")
    p.add_argument("source",type=Path);p.add_argument("destination",type=Path);p.add_argument("--report",type=Path,required=True)
    a=p.parse_args()
    if a.destination.exists():p.error("Choose a new replay destination.")
    a.destination.parent.mkdir(parents=True,exist_ok=True)
    fd,name=tempfile.mkstemp(dir=a.destination.parent)
    os.close(fd)
    temp=Path(name)
    try:
        t=time.perf_counter()
        with closing(sqlite3.connect(a.source.resolve().as_uri()+"?mode=ro",uri=True)) as source, closing(sqlite3.connect(temp)) as dest:
            source.row_factory=sqlite3.Row
            report=replay(source,dest)
        os.link(temp,a.destination)
        report.update(elapsed_seconds=round(time.perf_counter()-t,3),database_bytes=a.destination.stat().st_size)
        a.report.parent.mkdir(parents=True,exist_ok=True)
        a.report.write_text(json.dumps(report,indent=2)+"\n")
        print(json.dumps(report,indent=2))
    finally:temp.unlink(missing_ok=True)
