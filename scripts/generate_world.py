"""Generate a separate baseline population and write its measured run receipt."""
import argparse
import json
import os
import platform
import sqlite3
import shutil
import sys
import time
from pathlib import Path
try:
    import resource
except ImportError:
    resource=None
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from atlas.world import connect,seed,truth_path

def write_receipt(directory,label,seed_value,receipt):
    base=directory/f"{label}-seed-{seed_value}"
    suffix="resume" if receipt["preexisting_namespace"] else "repeat"
    counter=0
    while True:
        ident="" if counter==0 else f".{suffix}" if counter==1 else f".{suffix}-{counter}"
        path=base.parent/(base.name+ident+".json")
        try:
            with path.open("x",encoding="utf-8") as fp:
                json.dump(receipt,fp,indent=2)
                fp.write("\n")
            return path
        except FileExistsError:
            counter+=1

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--profile",choices=("tiny","demo","full","stress"),default="demo")
    parser.add_argument("--generator-version",type=int,choices=(2,3,4,5))
    parser.add_argument("--chronological",action="store_true",help="Generate the separate v3 capacity-constrained signed history.")
    parser.add_argument("--seed",type=int,default=42)
    parser.add_argument("--db",type=Path)
    parser.add_argument("--end-date",default="2026-11-30")
    parser.add_argument("--chunk-size",type=int,default=2000)
    parser.add_argument("--report-dir",type=Path,default=ROOT/"evidence/world")
    args=parser.parse_args()
    version=args.generator_version or (3 if args.chronological else 2)
    path=args.db or ROOT/"data"/(f"world-v{version}-"+args.profile)/"atlas.sqlite"
    print(f"Opening {path}",flush=True)
    started=time.perf_counter()
    existed=path.exists()
    c=connect(path)
    def show(done,total):
        if done%50000==0 or done==total:
            print(f"{done:,} / {total:,} attempts",flush=True)
    manifest=seed(c,args.profile,args.seed,end_date=args.end_date,chunk_size=args.chunk_size,progress=show,generator_version=version)
    truth=Path(truth_path(c))
    c.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    c.close()
    elapsed=time.perf_counter()-started
    rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss if resource else None
    try:
        import psutil
        total_ram=psutil.virtual_memory().total
    except (ImportError,OSError):
        total_ram=None
    receipt={"host_memory_bytes":total_ram,"free_disk_bytes_at_completion":shutil.disk_usage(path).free,"manifest":manifest,"db_path":str(path.relative_to(ROOT)) if path.is_relative_to(ROOT) else str(path),
             "elapsed_seconds":round(elapsed,3),"preexisting_namespace":existed,"database_bytes":path.stat().st_size,
             "evaluation_bytes":truth.stat().st_size,"machine":platform.machine(),"platform":platform.platform(),
             "python":platform.python_version(),"sqlite":sqlite3.sqlite_version,"cpu_count":os.cpu_count(),
             "peak_rss_bytes":(rss if sys.platform=="darwin" else rss*1024) if rss else None}
    args.report_dir.mkdir(parents=True,exist_ok=True)
    label=(f"revision{version}-" if version>=4 else "chronological-" if version==3 else "")+args.profile
    output=write_receipt(args.report_dir,label,args.seed,receipt)
    print(f"Complete in {elapsed:.2f} s. Receipt {output}",flush=True)

if __name__=="__main__":
    main()
