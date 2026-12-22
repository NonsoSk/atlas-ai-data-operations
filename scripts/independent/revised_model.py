"""Fit the current application on a disposable byte copy, then independently assess the revised signed world."""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
from atlas.research.quality import run_training
from atlas.runtime import copy_db
from atlas.world import connect
from scripts.independent.model_validation import compare

ROOT=Path(__file__).resolve().parents[2]
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--db",type=Path,default=ROOT/"data/independent-final-v5-full/atlas.sqlite")
    p.add_argument("--out",type=Path,default=ROOT/"evidence/independent/research/post-fix/v5")
    a=p.parse_args()
    with TemporaryDirectory(prefix="atlas-v5-training-") as directory:
        db=Path(directory)/"atlas.sqlite"
        for suffix in ("",".evaluation.sqlite"):
            copy_db(Path(str(a.db)+suffix),Path(str(db)+suffix))
        c=connect(db)
        try:run_training(c,a.out/"training")
        finally:c.close()
    compare(a.db,a.out/"five-seed.json",a.out/"training/model-card.json")
