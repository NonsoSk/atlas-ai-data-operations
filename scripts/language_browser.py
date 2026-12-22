"""Run the microphone exercise with a generated tone and a disposable local namespace."""
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.request import urlopen
ROOT=Path(__file__).resolve().parents[1]
def run():
    import socket
    with socket.socket() as sock:
        sock.bind(("127.0.0.1",0));port=sock.getsockname()[1]
    with tempfile.TemporaryDirectory(prefix="atlas-language-") as tmp:
        env={**os.environ,"ATLAS_DATA_DIR":tmp,"ATLAS_LANGUAGE_URL":f"http://127.0.0.1:{port}"}
        cli=[sys.executable,"atlasctl.py"]
        subprocess.run(cli+["seed","--name","language","--profile","tiny"],cwd=ROOT,env=env,check=True)
        out=Path(os.environ.get("ATLAS_LANGUAGE_EVIDENCE",ROOT/"evidence/browser")).resolve()
        out.mkdir(exist_ok=True,parents=True)
        with (out/"language-service.log").open("w") as log:
            proc=subprocess.Popen(cli+["serve","--local-demo","--name","language","--port",str(port)],cwd=ROOT,env=env,stdout=log,stderr=log)
            try:
                for _ in range(100):
                    try:
                        with urlopen(env["ATLAS_LANGUAGE_URL"]+"/api/health",timeout=.3):break
                    except OSError:time.sleep(.15)
                subprocess.run(["node","scripts/language-browser.mjs"],cwd=ROOT,env=env,check=True)
            finally:
                proc.terminate();proc.wait(timeout=20)
if __name__=="__main__":run()
