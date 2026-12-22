"""Generate fresh stamped synthetic trajectories in an isolated process, then independently score all of them."""
import argparse
import sqlite3
from pathlib import Path
from atlas.research.benchmark import run_benchmark
from scripts.independent.benchmark_validation import audit

target=Path(__file__).resolve().parents[2]/"evidence/independent/research/post-fix"
if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir",type=Path,default=target,
                        help="Directory for the scorecard, replay bundle and independent audit.")
    target=parser.parse_args().output_dir
    c=sqlite3.connect(":memory:")
    c.row_factory=sqlite3.Row
    try:run_benchmark(c,target/"suite")
    finally:c.close()
    print(audit(target/"domain-benchmark.json",target/"suite/benchmark-replays.zip")["counts"])
