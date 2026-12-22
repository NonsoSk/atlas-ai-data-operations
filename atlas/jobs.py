"""Persistent local work queue. A lease permits recovery after a worker exits."""
from datetime import datetime, timezone
import json
import io
from pathlib import Path
import secrets
import subprocess
import sys
import time

def init_jobs(c):
    c.execute('''CREATE TABLE IF NOT EXISTS app_jobs(id INTEGER PRIMARY KEY, project_id INTEGER NOT NULL REFERENCES projects(id), owner INTEGER NOT NULL REFERENCES users(id), kind TEXT NOT NULL, request_key TEXT NOT NULL, payload TEXT NOT NULL, status TEXT NOT NULL, progress INTEGER NOT NULL DEFAULT 0, tries INTEGER NOT NULL DEFAULT 0, lease REAL, token TEXT, result TEXT, detail TEXT, created_at TEXT NOT NULL, UNIQUE(owner,request_key))''')

def enqueue(c,project,user,kind,key,payload):
    if kind not in ('simulate','benchmark','train','report','validate','generate','import','audit'): raise ValueError('Unsupported job type')
    encoded=json.dumps(payload,sort_keys=True)
    if not key or len(key)>128: raise ValueError('Provide a bounded idempotency key')
    c.execute('INSERT INTO app_jobs(project_id,owner,kind,request_key,payload,status,created_at) VALUES(?,?,?,?,?,\'queued\',?) ON CONFLICT(owner,request_key) DO NOTHING',(project,user,kind,key,encoded,datetime.now(timezone.utc).isoformat()))
    r=c.execute('SELECT * FROM app_jobs WHERE owner=? AND request_key=?',(user,key)).fetchone()
    if (r['project_id'],r['kind'],r['payload'])!=(project,kind,encoded):
        c.rollback()
        raise ValueError('This request key refers to different work')
    c.commit(); return dict(r)

def cancel(c,jid,user):
    n=c.execute("UPDATE app_jobs SET status='cancelled',token=NULL,detail='Cancelled by owner' WHERE id=? AND owner=? AND status IN ('queued','running')",(jid,user)).rowcount
    c.commit(); return bool(n)

def claim(c,lease_seconds=900):
    c.execute('BEGIN IMMEDIATE'); now=time.time()
    c.execute("UPDATE app_jobs SET status='failed',detail='Worker lease expired after three attempts' WHERE status='running' AND tries>=3 AND lease<=?",(now,))
    row=c.execute("SELECT id FROM app_jobs WHERE status='queued' OR (status='running' AND lease<=? AND tries<3) ORDER BY id LIMIT 1",(now,)).fetchone()
    if not row: c.commit(); return None
    token=secrets.token_hex(16)
    c.execute("UPDATE app_jobs SET status='running',progress=10, lease=?,token=?,tries=tries+1 WHERE id=?",(now+lease_seconds,token,row[0])); c.commit()
    return dict(c.execute('SELECT * FROM app_jobs WHERE token=?',(token,)).fetchone())

class JobTransaction:
    """Keep domain writes and job completion in one SQLite transaction."""
    def __init__(self, connection):
        self.connection = connection

    def __getattr__(self, key):
        return getattr(self.connection, key)

    def commit(self):
        pass


def perform(c, db_path, j):
    out=Path(db_path).parent/'jobs'/str(j['id'])/str(j['tries'])
    out.mkdir(parents=True,exist_ok=True)
    kind=j['kind']; payload=json.loads(j['payload'])
    if kind=='report':
        from .reporting import generate
        return generate(c,out,j['project_id'])
    if kind=='validate':
        from .world_validation import inspect_world
        result=inspect_world(c,baseline=False)
        if not result['passed']: raise ValueError('Database validation failed: '+str(result['violations']))
        return result
    if kind=='audit':
        from .releases import release_gates
        return release_gates(c,j['project_id'],int(payload['release_id']))
    if kind=='import':
        from .workflows import task_action
        user=dict(c.execute('SELECT * FROM users WHERE id=?',(j['owner'],)).fetchone())
        return task_action(c,user,j['project_id'],payload,'import')
    if kind=='generate':
        from .world import connect,init_db,seed
        # The job owns a new independent database. Retries resume committed seed groups.
        path=out.parent/'population.sqlite';target=connect(path)
        def report(done,total):
            c.execute("UPDATE app_jobs SET progress=?,lease=? WHERE id=? AND token=?",
                      (min(95,10+int(85*done/total)),time.time()+900,j['id'],j['token']))
            c.connection.commit()
        try:
            init_db(target)
            result=seed(target,profile=payload['profile'],seed=int(payload.get('seed',42)),progress=report)
            return {'population':str(path),'manifest':result}
        finally:target.close()
    from .research import run_simulations,run_training,run_benchmark
    return {'simulate':run_simulations,'train':run_training,'benchmark':run_benchmark}[kind](c,out)


def execute_claim(db_path,jid,token):
    from .world import connect
    c=connect(str(db_path))
    try:
        row=c.execute("SELECT * FROM app_jobs WHERE id=? AND token=? AND status='running'",(jid,token)).fetchone()
        if not row:return
        j=dict(row)
        try:
            result=perform(JobTransaction(c),db_path,j)
            from .storage import LocalArtifactStore
            store=LocalArtifactStore(Path(db_path).parent/'jobs')
            prefix=f"{jid}/{j['tries']}"
            store.put(prefix+'/result.json',io.BytesIO(json.dumps(result,default=str,ensure_ascii=False).encode()))
            n=c.execute("UPDATE app_jobs SET status='complete',progress=100,result=?,detail=NULL,lease=NULL WHERE id=? AND token=? AND status='running'",(json.dumps(result,default=str),jid,token)).rowcount
            if n:c.commit()
            else:c.rollback()
        except Exception as error:
            c.rollback()
            c.execute("UPDATE app_jobs SET status='failed',detail=?,lease=NULL WHERE id=? AND token=? AND status='running'",(f'{type(error).__name__}: {error}'[:500],jid,token))
            c.commit()
    finally:c.close()


def work_once(db_path,stop_event=None):
    from .world import connect
    c=connect(str(db_path))
    try:
        j=claim(c)
        if not j:return False
        proc=subprocess.Popen([sys.executable,'-m','atlas.jobs',str(Path(db_path).resolve()),str(j['id']),j['token']],cwd=Path(__file__).resolve().parents[1])
        try:
            while proc.poll() is None:
                state=c.execute("SELECT token,status FROM app_jobs WHERE id=?",(j['id'],)).fetchone()
                if (stop_event and stop_event.is_set()) or state[0]!=j['token'] or state[1]!='running':
                    if state[1]=='running' and state[0]==j['token'] and stop_event and stop_event.is_set():
                        proc.terminate();proc.wait(timeout=10)
                        c.execute("UPDATE app_jobs SET lease=0 WHERE id=? AND token=? AND status='running'",(j['id'],j['token']));c.commit()
                    break
                time.sleep(.15)
        finally:
            if proc.poll() is None:
                proc.terminate()
                try:proc.wait(timeout=10)
                except subprocess.TimeoutExpired:proc.kill();proc.wait()
        if proc.returncode and not (stop_event and stop_event.is_set()):
            c.execute("UPDATE app_jobs SET lease=0,detail='Worker process exited; retrying' WHERE id=? AND token=? AND status='running'",(j['id'],j['token']));c.commit()
        return True
    finally:c.close()


def retry(c,jid,user):
    n=c.execute("UPDATE app_jobs SET status='queued',progress=0,lease=NULL,token=NULL,detail=NULL WHERE id=? AND owner=? AND status IN ('failed','cancelled') AND tries<3",(jid,user)).rowcount
    c.commit();return bool(n)


if __name__=='__main__':
    execute_claim(sys.argv[1],int(sys.argv[2]),sys.argv[3])
