"""Resolve and then reverse an attempt without changing its immutable first acceptance."""
from pathlib import Path
import argparse,json,sqlite3,subprocess,sys,types
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from atlas.insights import production_period

def measure(baseline=False):
    series=production_period
    if baseline:
        module=types.ModuleType('atlas.original_finance_insights'); module.__package__='atlas'
        source=subprocess.check_output(['git','show','22976ea:atlas/insights.py'],text=True,cwd=ROOT)
        exec(compile(source,'22976ea:atlas/insights.py','exec'),module.__dict__);series=module.production_period
    c=sqlite3.connect(':memory:')
    c.executescript("""
        CREATE TABLE work_items(id,project_id,owner_id); CREATE TABLE projects(id); CREATE TABLE users(id);
        CREATE TABLE attempts(id,task_id,status); CREATE TABLE reviews(attempt_id,decision,created_at);
        CREATE TABLE op_adjudications(attempt_id,decision,created_at); INSERT INTO projects VALUES(1);
        INSERT INTO work_items VALUES(1,1,1); INSERT INTO attempts VALUES(2,1,'accepted');
        INSERT INTO reviews VALUES(2,'accept','2026-11-20'),(2,'return','2026-11-21');
        INSERT INTO op_adjudications VALUES(2,'accept','2026-12-02');
    """)
    def count():return series(c,1,'2026-11-01','2027-01-01')
    before=count()
    c.executescript("INSERT INTO op_adjudications VALUES(2,'return','2027-01-02'); UPDATE attempts SET status='rework' WHERE id=2;")
    after=count();c.close()
    return dict(basis='first resolved acceptance per distinct task, events through 2026-12-31',before=before,after_later_appeal=after,expected={'2026-12':1},matches=before==after=={'2026-12':1})

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--baseline',action='store_true');ap.add_argument('--output',type=Path,required=True);args=ap.parse_args()
    r=measure(args.baseline);args.output.write_text(json.dumps(r,indent=2)+'\n');print(r)
