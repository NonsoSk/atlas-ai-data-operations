"""Atlas operator commands, intentionally shell-independent."""
import argparse
import json
import os
from pathlib import Path
import platform
import secrets
import shutil
import signal
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
from urllib.request import urlopen, Request
from .runtime import ROOT,DATA,BANNER,namespace,atomic_text,prepare,copy_db,named_lock

def run(args,**options):
    program=shutil.which(str(args[0])) or str(args[0])
    return subprocess.run([program,*[str(a) for a in args[1:]]],cwd=ROOT,check=True,**options)

def verify_suite(command, port, name):
    evidence=ROOT/'evidence'
    evidence.mkdir(exist_ok=True)
    steps=[]
    def check(label,args,**options):
        start=time.monotonic()
        ok=False
        try:
            run(args,**options)
            ok=True
        finally:
            steps.append({'step':label,'passed':ok,'seconds':round(time.monotonic()-start,3)})
            if command=='verify':
                atomic_text(evidence/'final-verification.json',json.dumps({'label':BANNER,'steps':steps},indent=2)+'\n')
    if command in ('test','verify'):
        args=[sys.executable,'-m','pytest','-q','tests']
        if command=='verify':
            args.append('--junitxml='+str(evidence/'tests.xml'))
            with (evidence/'test-results.txt').open('w') as transcript:
                try:
                    check('Python regression suite',args,stdout=transcript,stderr=subprocess.STDOUT,
                          env={**os.environ,'ATLAS_ACTION_AUDIT':str(evidence/'operation-actions.json')})
                finally:
                    transcript.flush()
                    print((evidence/'test-results.txt').read_text(),flush=True)
        else:check('Python regression suite',args)
        check('Frontend tests',['npm','test'])
        check('TypeScript and production build',['npm','run','build'])
    if command in ('test-e2e','screenshots','verify'):
        check('Cross-role pilot, accessibility and restart',[sys.executable,'scripts/browser_test.py','--port',str(port+1)])
        for label,script in [('Precise annotations','verify_annotations'),('Language consent and audio','language_browser'),
                ('Mapped dataset and release handoff','workbench_browser'),('Research interactions','research_browser'),
                ('Transactional and specialist controls','primary_action_browser'),
                ('Keyboard, navigation, filters and export controls','utility_browser')]:
            check(label,[sys.executable,'scripts/'+script+'.py'])
    if command=='verify':
        for op in ['validate','report','backup','restore-test']:
            check(op,[sys.executable,'atlasctl.py',op,'--name',name])
        check('Benchmark archive readback',[sys.executable,'scripts/verify-replays.py'])
        pg_bin=os.environ.get('ATLAS_PG_BIN') or (Path(shutil.which('initdb')).parent if shutil.which('initdb') else None)
        if pg_bin and os.name!='nt':
            check('Private PostgreSQL registry, permissions and HTTP readback',
                  [sys.executable,'scripts/verify_pg_registry.py','--pg-bin',str(pg_bin),'--http'])
        check('Repository document links',[sys.executable,'scripts/verify_links.py'])

def output(data):
    print(json.dumps(data,indent=2,ensure_ascii=False,default=str),flush=True)

def doctor(port):
    from .prerequisites import memory
    usage=shutil.disk_usage(ROOT); mem,available=memory()
    with socket.socket() as s:
        try: occupied=s.connect_ex(('127.0.0.1',port))==0
        except OSError: occupied=None
    result={'system':platform.platform(),'architecture':platform.machine(),'python':platform.python_version(),'sqlite':sqlite3.sqlite_version,
            'node':shutil.which('node'),'npm':shutil.which('npm'),'docker':shutil.which('docker'),'disk_free_bytes':usage.free,'memory_bytes':mem,'memory_available_bytes':available,
            'loopback_port':port,'port_in_use':occupied,'guidance':'Native launch uses Python 3.14. The included built client works without Node; rebuilding requires Node and npm. Change --port to resolve a collision.'}
    output(result); return 0 if usage.free>250_000_000 and sys.version_info>=(3,14) else 1

def checked_marker(folder):
    marker=folder/'namespace.json'
    if not marker.exists(): raise ValueError('No initialized disposable Atlas namespace here.')
    config=json.loads(marker.read_text())
    if config.get('application')!='Atlas' or config.get('namespace')!=folder.name or not config.get('disposable'):
        raise ValueError('A matching disposable Atlas namespace marker is required.')
    return config

def probe(port):
    try:
        with urlopen(f'http://127.0.0.1:{port}/api/health',timeout=1) as r:return json.load(r)
    except (OSError,ValueError):return {}

def start(a,folder):
    active=folder/'service.json'
    if active.exists():
        prev=json.loads(active.read_text())
        if probe(prev['port']).get('instance')==prev['instance']:
            print(f"Atlas is ready at http://127.0.0.1:{prev['port']}/");return
    if not (ROOT/'web/dist/index.html').exists():
        run(['npm','ci','--no-audit','--no-fund']);run(['npm','run','build'])
    if probe(a.port):raise ValueError('Port already serves another Atlas namespace. Choose another --port.')
    token=secrets.token_urlsafe(18)
    log=(folder/'service.log').open('ab')
    flags={'creationflags':subprocess.CREATE_NEW_PROCESS_GROUP} if os.name=='nt' else {'start_new_session':True}
    args=[sys.executable,str(ROOT/'atlasctl.py'),'serve','--name',a.name,'--port',str(a.port),'--local-demo']
    p=subprocess.Popen(args,cwd=ROOT,stdout=log,stderr=log,stdin=subprocess.DEVNULL,env={**os.environ,'ATLAS_INSTANCE':token},**flags)
    log.close()
    for _ in range(90):
        if p.poll() is not None: raise ValueError(f'Service exited. Inspect {folder}/service.log or choose a free port.')
        if probe(a.port).get('instance')==token:break
        time.sleep(.2)
    else: p.terminate(); raise ValueError('Readiness timed out. See service.log.')
    atomic_text(active,json.dumps({'pid':p.pid,'port':a.port,'instance':token}),True)
    print(f'Atlas is ready at http://127.0.0.1:{a.port}/\nChoose Project lead and Open workspace. Password-based demo access is stored in {folder}/demo-password.txt')
def stop(folder):
    f=folder/'service.json'
    if not f.exists():return
    item=json.loads(f.read_text()); token=item.get('instance')
    identity=probe(item['port'])
    if token and identity.get('instance')==token:
        if identity.get('pid',item['pid'])!=item['pid']: raise ValueError('Service identity changed. Refusing to signal the recorded PID.')
        os.kill(item['pid'],signal.SIGTERM)
        for _ in range(75):
            if probe(item['port']).get('instance')!=token:break
            time.sleep(.2)
        else:raise ValueError('Service is still running. Inspect service.log.')
    elif not identity:
        from psutil import pid_exists
        if pid_exists(item['pid']):
            raise ValueError('Cannot verify the running process over loopback. Service metadata was retained.')
    else:
        raise ValueError('The port identifies a different Atlas instance. Service metadata was retained.')
    f.unlink()
def main():
    cmd=argparse.ArgumentParser(description='Atlas · '+BANNER)
    cmd.add_argument('command',choices='doctor demo seed serve migrate validate restore-labels train benchmark simulate test test-e2e report screenshots verify reset-demo backup restore-test restore-artifacts stop'.split())
    cmd.add_argument('--name');cmd.add_argument('--profile',choices=['tiny','demo','full','stress'],default='demo');cmd.add_argument('--seed',type=int,default=42)
    cmd.add_argument('--generator-version',type=int,choices=[2,3,4,5],help='Fresh full and stress namespaces default to 5; existing namespaces retain their signed version.')
    cmd.add_argument('--baseline',action='store_true',help='Validate the immutable signed full or chronological source directly.')
    cmd.add_argument('--port',type=int,default=int(os.environ.get('ATLAS_PORT','8765')));cmd.add_argument('--local-demo',action='store_true');cmd.add_argument('--output',type=Path)
    a=cmd.parse_args(); a.name=a.name or (a.profile if a.command=='seed' else 'demo'); folder=namespace(a.name); db=folder/'atlas.sqlite'
    try:
        if a.command=='doctor':return doctor(a.port)
        if a.command in ('demo','seed'):
            folder=prepare(a.name,a.profile,a.seed,a.generator_version)
            if a.command=='demo':start(a,folder)
            else:print('Ready:',folder)
        elif a.command=='restore-labels':
            checked_marker(folder)
            from .world import restore_labels
            with named_lock(folder,'prepare'):
                result=restore_labels(folder/'baseline.sqlite')
                result['live']=restore_labels(db)
            output(result)
        elif a.command=='validate' and (a.baseline or checked_marker(folder).get('generator_version',2)>=3):
            checked_marker(folder)
            from .world import connect
            from .world_validation import inspect_world
            from contextlib import closing
            c=connect(folder/'baseline.sqlite')
            with closing(c):
                out=inspect_world(c,baseline=True)
            if not a.baseline:
                with closing(connect(db)) as live:
                    out['live']=inspect_world(live,baseline=False)
                    out['passed']=out['passed'] and out['live']['passed']
            if a.output:atomic_text(a.output,json.dumps(out,indent=2)+'\n')
            output(out)
            if not out['passed']:return 1
        elif a.command=='migrate':
            checked_marker(folder)
            if not db.is_file(): raise ValueError('Seed the named namespace before migrating it.')
            from .schema_upgrade import upgrade
            with named_lock(folder,'prepare'):
                print('Current schema revision:',upgrade(db))
        elif a.command=='stop': checked_marker(folder);stop(folder)
        elif a.command=='serve':
            import uvicorn
            from .server import app_for
            config=checked_marker(folder) if db.exists() else {'profile':a.profile,'seed':a.seed}
            prepare(a.name,config['profile'],config['seed'])
            host='0.0.0.0' if os.environ.get('ATLAS_CONTAINER')=='1' else '127.0.0.1'
            with named_lock(folder,'service'):
                uvicorn.run(app_for(db,local_demo=a.local_demo and host=='127.0.0.1'),host=host,port=a.port,access_log=False)
        elif a.command=='reset-demo':
            checked_marker(folder); stop(folder)
            with named_lock(folder,'service'),named_lock(folder,'prepare'):
                src=folder/'baseline.sqlite'
                if not src.exists(): raise ValueError('Missing read-only baseline.')
                copy_db(src,db)
            config=checked_marker(folder)
            prepare(a.name,config['profile'],config['seed'])
            print('Restored the disposable namespace',a.name)
        elif a.command in ('backup','restore-test','restore-artifacts'):
            from .backup import create,inspect_or_restore
            checked_marker(folder); dest=a.output or folder/'backup.sqlite'
            if a.command=='backup':
                if dest.resolve()==db.resolve() or (dest.exists() and dest.resolve()!=(folder/'backup.sqlite').resolve()):raise ValueError('Choose a new backup destination.')
                create(db,dest);print('Verified backup:',dest)
            elif a.command=='restore-artifacts':
                output(inspect_or_restore(dest,folder))
            else:
                if not dest.exists():raise ValueError('Create a backup first.')
                with tempfile.TemporaryDirectory() as tmp:
                    restored=Path(tmp)/'restored.sqlite';copy_db(dest.resolve(),restored); con=sqlite3.connect(restored)
                    issues=con.execute('PRAGMA foreign_key_check').fetchall(); n=con.execute('SELECT count(*) FROM attempts').fetchone()[0];con.close()
                    if issues:raise ValueError('Restored foreign key violations')
                    output({'integrity':'ok','attempts':n,'foreign_key_errors':0,'job_artifacts':inspect_or_restore(restored)})
        elif a.command in ('test','test-e2e','screenshots','verify'):
            verify_suite(a.command,a.port,a.name)
        else:
            checked_marker(folder)
            from .world import connect
            c=connect(str(db));dest=a.output or ROOT/'reports'/a.name
            try:
                if a.command=='report':
                    from .reporting import generate
                    output(generate(c,dest,1))
                elif a.command=='validate':
                    from .world_validation import inspect_world
                    out=inspect_world(c,baseline=False);output(out)
                    if out.get('passed') is False or out.get('ok') is False:return 1
                else:
                    from .research import run_training,run_simulations,run_benchmark
                    output({'train':run_training,'simulate':run_simulations,'benchmark':run_benchmark}[a.command](c,dest));c.commit()
            finally:c.close()
    except (ValueError,OSError,sqlite3.DatabaseError,subprocess.CalledProcessError) as exc:print(f'Atlas: {exc}',file=sys.stderr);return 1
    return 0
