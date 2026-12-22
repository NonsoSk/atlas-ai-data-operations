"""Filesystem and isolation boundary for disposable local Atlas workspaces."""
from pathlib import Path
import json
import os
import re
import secrets
import sqlite3
import tempfile

ROOT = Path(__file__).resolve().parents[1]
DATA = Path(os.environ.get('ATLAS_DATA_DIR', ROOT / 'data')).resolve()
BANNER = 'Synthetic data • Portfolio simulation'

def namespace(name):
    if not re.fullmatch(r'[a-z][a-z0-9-]{0,39}', name):
        raise ValueError('Use a lowercase namespace starting with a letter, up to 40 characters.')
    return DATA / name

def atomic_text(path, value, private=False):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile('w', dir=path.parent, delete=False, encoding='utf8') as handle:
        handle.write(value)
        temporary = Path(handle.name)
    if private:
        temporary.chmod(0o600)
    os.replace(temporary, path)

def credentials(folder):
    f = folder / 'demo-password.txt'
    if not f.exists():
        atomic_text(f, secrets.token_urlsafe(24), private=True)
    return f.read_text().strip()

def copy_db(source, destination):
    destination.parent.mkdir(parents=True, exist_ok=True)
    source_db = sqlite3.connect(source.as_uri()+'?mode=ro', uri=True)
    dest_db = sqlite3.connect(destination)
    try:
        source_db.backup(dest_db)
        if dest_db.execute('PRAGMA quick_check').fetchone()[0] != 'ok':
            raise ValueError('Backup integrity check failed')
    finally:
        source_db.close(); dest_db.close()

def prepare(name='demo', profile='demo', seed_value=42,generator_version=None):
    with named_lock(namespace(name),'prepare'):
        return _prepare(name,profile,seed_value,generator_version)


def _prepare(name, profile, seed_value,generator_version=None):
    from .world import connect, init_db, seed
    from .op_seed import init_ops, seed_ops, provision_demo
    from .jobs import init_jobs
    from .finance_tools import init_finance
    from .planning import init_plans
    from .briefs import init_briefs
    from .snapshots import init_snapshots
    from .dataset_workbench import init_workbench
    from .governance import init_governance
    folder=namespace(name); folder.mkdir(parents=True, exist_ok=True)
    marker=folder/'namespace.json'; db=folder/'atlas.sqlite'; baseline=folder/'baseline.sqlite'
    expected={'application':'Atlas','namespace':name,'profile':profile,'seed':seed_value,'disposable':True}
    if marker.exists():
        saved=json.loads(marker.read_text())
        if any(saved.get(k)!=v for k,v in expected.items()):
            raise ValueError('Namespace already uses different seed settings. Choose another --name.')
        existing_version=saved.get('generator_version',2)
        if generator_version is not None and generator_version!=existing_version:
            raise ValueError('Namespace already uses a different generator version. Choose another --name.')
        generator_version=existing_version
    else:
        generator_version=generator_version or (5 if profile in ('full','stress') else 2)
    if generator_version not in (2,3,4,5):raise ValueError('Choose generator version 2, 3, 4 or 5.')
    expected['generator_version']=generator_version
    if not marker.exists() and (db.exists() or baseline.exists()):
        raise ValueError('Existing database lacks an Atlas namespace marker. Choose another name.')
    atomic_text(marker,json.dumps(expected,indent=2))
    if not baseline.exists():
        staging=folder/'seed-staging.sqlite'; c=connect(str(staging))
        try:
            init_db(c)
            def show_progress(done,total):
                if profile in ('full','stress') and (done==total or done%20000==0):
                    print(f'{profile}: {done:,} / {total:,} attempts committed',flush=True)
            seed(c,profile=profile,seed=seed_value,progress=show_progress,generator_version=generator_version)
            # Preserve existing v2 reset fixtures. Keep new v3 signed baselines free
            # of interactive sample tasks and move those fixtures to the live copy.
            if generator_version==2:
                init_ops(c);seed_ops(c);init_jobs(c);init_finance(c);init_plans(c);init_briefs(c);init_snapshots(c);init_workbench(c);init_governance(c)
                from .research import seed_research
                seed_research(c)
            c.commit();c.execute('PRAGMA wal_checkpoint(TRUNCATE)')
        finally: c.close()
        side=Path(str(staging)+'.evaluation.sqlite')
        if side.exists(): os.replace(side,Path(str(baseline)+'.evaluation.sqlite'))
        os.replace(staging,baseline)
    if not db.exists(): copy_db(baseline,db)
    baseline_truth=Path(str(baseline)+'.evaluation.sqlite'); live_truth=Path(str(db)+'.evaluation.sqlite')
    if not baseline_truth.exists():
        from .world import restore_labels
        restore_labels(baseline)
    if not live_truth.exists():
        fd,filename=tempfile.mkstemp(prefix='evaluation-',suffix='.sqlite',dir=folder)
        temporary=Path(filename);os.close(fd)
        try:
            copy_db(baseline_truth,temporary)
            os.replace(temporary,live_truth)
        finally:temporary.unlink(missing_ok=True)
    from .schema_upgrade import upgrade
    upgrade(db)
    c=connect(str(db))
    try:
        from .downloads import bind_registry_namespace
        bind_registry_namespace(c,db)
        init_ops(c); seed_ops(c); init_jobs(c); init_finance(c); init_plans(c); init_briefs(c); init_snapshots(c); init_workbench(c); init_governance(c); provision_demo(c, credentials(folder)); c.commit()
        if generator_version>=3:
            from .research import seed_research
            seed_research(c)
        if profile == 'demo':
            from .research import run_benchmark, run_training, seed_research
            seed_research(c)
            from .research.quality import VERSION as model_version
            from .research.benchmark import VERSION as suite_version,GRADER_VERSION
            for kind, version, calculate in [('training',model_version,run_training),('benchmark',suite_version,run_benchmark)]:
                prior=c.execute("SELECT id,name,result FROM research_runs WHERE kind=? AND project_id IS NULL ORDER BY id DESC LIMIT 1",(kind,)).fetchone()
                if prior and prior["name"]==version and (kind=="training" or json.loads(prior["result"]).get("scoring_version")==GRADER_VERSION):
                    continue
                # Keep pre-upgrade reports, estimators, instructor records and replay bundles byte-for-byte.
                target=folder/"seed-research"
                if prior:
                    target=target/(version if kind=="training" else version+"-"+GRADER_VERSION)
                if kind=="training" and prior:
                    calculate(c,target,model_dir=target/"models")
                else:
                    calculate(c,target)
    finally: c.close()
    return folder

# Cross-platform, advisory lock. Windows locks one byte; POSIX locks the descriptor.
from contextlib import contextmanager

@contextmanager
def named_lock(folder, purpose):
    folder.mkdir(parents=True, exist_ok=True)
    f=(folder/(purpose+'.lock')).open('a+b')
    if f.tell()==0:f.write(b'0');f.flush()
    f.seek(0)
    try:
        if os.name=='nt':
            import msvcrt
            msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
        else:
            import fcntl
            fcntl.flock(f.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
    except OSError:
        f.close();raise ValueError(f'The {purpose} operation is already active in {folder.name}.')
    try:yield
    finally:f.close()
