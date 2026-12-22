"""Serve a freshly prepared disposable demo and check the workspace utility controls."""
import asyncio
import os
from pathlib import Path
import socket
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))


async def verify():
    with tempfile.TemporaryDirectory(prefix="atlas-utility-browser-") as tmp:
        os.environ["ATLAS_DATA_DIR"]=tmp
        from atlas.runtime import prepare
        from atlas.server import app_for
        import uvicorn
        db=prepare("utility-browser")/"atlas.sqlite"
        with socket.socket(socket.AF_INET,socket.SOCK_STREAM) as sock:
            sock.bind(("127.0.0.1",0))
            port=sock.getsockname()[1]
            server=uvicorn.Server(uvicorn.Config(app_for(db,local_demo=True),host="127.0.0.1",port=port,log_level="error",access_log=False))
            active=asyncio.create_task(server.serve(sockets=[sock]))
            proc=None
            try:
                async with asyncio.timeout(15):
                    while not server.started:
                        if active.done():await active;raise RuntimeError("App stopped before readiness")
                        await asyncio.sleep(.05)
                proc=await asyncio.create_subprocess_exec("node","scripts/utility-browser.mjs",cwd=ROOT,env={**os.environ,"ATLAS_UTILITY_URL":f"http://127.0.0.1:{port}"})
                if await asyncio.wait_for(proc.wait(),120):
                    raise RuntimeError("Browser utility verification failed")
            finally:
                if proc is not None and proc.returncode is None:
                    proc.terminate()
                    await proc.wait()
                server.should_exit=True
                await active

if __name__=="__main__":asyncio.run(verify())
