"""Verify the research workspace against a freshly prepared, disposable local demo."""
import asyncio
from contextlib import closing
import json
import os
from pathlib import Path
import socket
import sqlite3
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


async def verify():
    import uvicorn
    receipt=Path(os.environ.get("ATLAS_RESEARCH_RECEIPT",ROOT/"evidence/research/browser.json")).resolve()
    images=Path(os.environ.get("ATLAS_RESEARCH_SCREENSHOTS",ROOT/"reports/screenshots")).resolve()

    with tempfile.TemporaryDirectory(prefix="atlas-research-browser-") as tmp:
        os.environ["ATLAS_DATA_DIR"] = tmp
        from atlas.runtime import prepare
        from atlas.server import app_for

        folder = prepare("browser-research", profile="demo", seed_value=42)
        database = folder / "atlas.sqlite"
        with closing(sqlite3.connect(database)) as db:
            counts = dict(db.execute(
                "SELECT kind,count(*) FROM research_runs WHERE kind IN ('benchmark','training') GROUP BY kind"
            ))
            if not counts.get("benchmark") or not counts.get("training"):
                raise RuntimeError("Fresh demo lacks its trained QA model or scored baseline suite.")
            attempts = db.execute("SELECT count(*) FROM attempts").fetchone()[0]
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
            config = uvicorn.Config(app_for(database, local_demo=True), host="127.0.0.1", port=port,
                                    log_level="error", access_log=False)
            server = uvicorn.Server(config)
            serving = asyncio.create_task(server.serve(sockets=[sock]))
            browser = None
            try:
                async with asyncio.timeout(20):
                    while not server.started:
                        if serving.done():
                            await serving
                            raise RuntimeError("The isolated local server stopped before it became ready.")
                        await asyncio.sleep(.05)
                browser = await asyncio.create_subprocess_exec(
                    "node", "scripts/research-browser.mjs", cwd=ROOT,
                    env={**os.environ, "ATLAS_RESEARCH_URL":f"http://127.0.0.1:{port}",
                         "ATLAS_RESEARCH_SCREENSHOTS":str(images),"ATLAS_RESEARCH_RECEIPT":str(receipt)},
                )
                if await asyncio.wait_for(browser.wait(), timeout=150):
                    raise RuntimeError("The research workspace failed Chromium verification.")
            finally:
                if browser is not None and browser.returncode is None:
                    browser.terminate()
                    try:
                        await asyncio.wait_for(browser.wait(), timeout=5)
                    except TimeoutError:
                        browser.kill()
                        await browser.wait()
                server.should_exit = True
                await serving
        with closing(sqlite3.connect(database)) as db:
            saved = db.execute("SELECT count(*) FROM research_ratings").fetchone()[0]
            dispositions = db.execute("SELECT count(*) FROM research_dispositions").fetchone()[0]
            if not saved or not dispositions:
                raise RuntimeError("The independent rating or QA disposition did not persist.")
        path=receipt
        report = json.loads(path.read_text())
        report["fresh_demo"] = {"seed":42, "profile":"demo", "attempts_before_browser":attempts,
                                "prepared_runs":counts, "persisted_blind_ratings":saved,
                                "persisted_qa_dispositions":dispositions}
        path.write_text(json.dumps(report, indent=2) + "\n")
        print(f"Verified {len(report['checks'])} browser workflows. Receipt: {path}")


if __name__ == "__main__":
    asyncio.run(verify())
