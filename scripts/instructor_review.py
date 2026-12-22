"""Show isolated simulation truth after an in-app incident investigation has been recorded."""
import argparse
import json
import sqlite3
import sys
from contextlib import closing
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from atlas.world_instructor import compare
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("database",type=Path)
    p.add_argument("--event",required=True,type=int)
    p.add_argument("--attempt",required=True,type=int)
    p.add_argument("--reveal",action="store_true")
    a=p.parse_args()
    try:
        with closing(sqlite3.connect(a.database.resolve().as_uri()+"?mode=ro",uri=True)) as db:
            db.row_factory=sqlite3.Row
            print(json.dumps(compare(db,event_id=a.event,attempt_id=a.attempt,reveal=a.reveal),indent=2))
    except (sqlite3.Error,OSError,ValueError) as exc:
        p.exit(1,f"{exc}\n")
