"""Serve one disposable copy on an ephemeral loopback port for the dataset browser checks."""
import asyncio
import os
import socket
import sys
import tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from atlas.world import connect,seed
from atlas.op_seed import init_ops,provision_demo,seed_ops
from atlas.runtime import credentials
from atlas.jobs import init_jobs
from atlas.dataset_workbench import init_workbench
from atlas.research import seed_research
from atlas.server import app_for

async def verify():
    import uvicorn
    with tempfile.TemporaryDirectory(prefix="atlas-workbench-ui-") as folder,socket.socket(socket.AF_INET,socket.SOCK_STREAM) as sock:
        db=Path(folder)/"isolated.sqlite"
        c=connect(db)
        try:
            seed(c,"demo");init_ops(c);seed_ops(c);init_jobs(c);init_workbench(c);seed_research(c);provision_demo(c,credentials(Path(folder)));c.commit()
        finally:c.close()
        sock.bind(("127.0.0.1",0))
        port=sock.getsockname()[1]
        conf=uvicorn.Config(app_for(db,local_demo=True),host="127.0.0.1",port=port,log_level="error",access_log=False)
        server=uvicorn.Server(conf);running=asyncio.create_task(server.serve(sockets=[sock]))
        try:
            while not server.started:
                if running.done():await running;raise RuntimeError("Local server stopped before readiness.")
                await asyncio.sleep(.05)
            proc=await asyncio.create_subprocess_exec("node","scripts/workbench-browser.mjs",cwd=ROOT,
                 env={**os.environ,"ATLAS_WORKBENCH_URL":f"http://127.0.0.1:{port}"})
            if await proc.wait():raise RuntimeError("Dataset workbench browser verification failed.")
        finally:server.should_exit=True;await running
if __name__=="__main__":asyncio.run(verify())
