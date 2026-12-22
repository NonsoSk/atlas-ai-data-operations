"""Launch two successive service processes on one isolated database to test persistence."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from urllib.request import urlopen
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))

def run(port):
    with tempfile.TemporaryDirectory(prefix='atlas-browser-') as tmp:
        env={**os.environ,'ATLAS_DATA_DIR':tmp,'ATLAS_URL':f'http://127.0.0.1:{port}','ATLAS_BROWSER_STATE':str(Path(tmp)/'state.json')}
        subprocess.run([sys.executable,'atlasctl.py','seed','--name','browser','--profile','demo'],cwd=ROOT,env=env,check=True)
        for phase in ['interact','restart']:
            with (ROOT/'evidence'/'browser-service.log').open('ab') as log:
                proc=subprocess.Popen([sys.executable,'atlasctl.py','serve','--name','browser','--local-demo','--port',str(port)],cwd=ROOT,env=env,stdout=log,stderr=log)
                try:
                    for _ in range(100):
                        if proc.poll() is not None:raise RuntimeError('Browser test service exited, inspect evidence/browser-service.log')
                        try:
                            with urlopen(env['ATLAS_URL']+'/api/health',timeout=.5) as r:
                                if json.load(r)['status']=='ready':break
                        except OSError:time.sleep(.15)
                    else: raise TimeoutError('Readiness timed out')
                    subprocess.run(['node','scripts/browser.mjs',phase],env=env,cwd=ROOT,check=True)
                finally:
                    proc.terminate();proc.wait(timeout=20)
        from reconcile_pilot import reconcile
        state=json.loads(Path(env['ATLAS_BROWSER_STATE']).read_text());reconcile(Path(tmp)/'browser/atlas.sqlite',state['task'],state['release'])
        subprocess.run([sys.executable,'scripts/package_consumer.py','evidence/browser/release.zip','--output','evidence/browser/consumer.json'],cwd=ROOT,check=True)
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--port',type=int,default=8766);run(ap.parse_args().port)
