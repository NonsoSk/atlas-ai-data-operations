"""Rebuild a local Git revision with new environments, then start and recover its demo."""
from http.cookiejar import CookieJar
import json
import os
from pathlib import Path
import platform
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from urllib.request import build_opener, HTTPCookieProcessor, Request

ROOT = Path(__file__).resolve().parents[1]


def main():
    if sys.version_info[:2] != (3, 14):
        raise SystemExit("Use Python 3.14.")
    evidence = ROOT / "evidence"
    evidence.mkdir(exist_ok=True)
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    result = {"label": "Synthetic data • Portfolio simulation", "revision": revision,
              "python": platform.python_version(), "platform": platform.platform(), "steps": []}
    with tempfile.TemporaryDirectory(prefix="atlas-clean-") as temp, (evidence / "clean-install.log").open("w") as log:
        checkout = Path(temp) / "atlas"
        subprocess.run(["git", "clone", "--quiet", "--no-hardlinks", str(ROOT), str(checkout)], check=True)
        env = {**os.environ, "ATLAS_DATA_DIR": str(checkout / "data"), "PIP_CACHE_DIR": str(ROOT / ".cache/pip"),
               "PIP_INDEX_URL": "https://pypi.org/simple", "PIP_DISABLE_PIP_VERSION_CHECK": "1"}
        env.pop("ATLAS_SYSTEM_PYTHON", None)
        env.pop("ATLAS_CONTAINER", None)

        def step(label, cmd):
            print(label, flush=True)
            log.write("\n" + label + "\n")
            log.flush()
            start = time.monotonic()
            r = subprocess.run(cmd, cwd=checkout, stdout=log, stderr=log, env=env)
            result["steps"].append({"step": label, "return_code": r.returncode,
                                    "seconds": round(time.monotonic()-start, 3)})
            (evidence / "clean-install.json").write_text(json.dumps(result, indent=2) + "\n")
            r.check_returncode()

        cli = [sys.executable, "atlasctl.py"]
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        origin = f"http://127.0.0.1:{port}"
        try:
            step("Clean-start command, locked Python install, migrate, seed and serve",
                 cli + ["demo", "--port", str(port)])
            client = build_opener(HTTPCookieProcessor(CookieJar()))
            with client.open(Request(origin+"/api/demo-login", data=b'{"role":"lead"}',
                             headers={"Content-Type":"application/json"})) as response:
                assert json.load(response)["user"]["role"] == "lead"
            with client.open(origin+"/api/research/overview?project_id=1") as response:
                research = json.load(response)
            assert research["models"] and research["benchmarks"]
            with client.open(origin+"/api/portfolio?project_id=1") as response:
                assert response.status == 200
            result["served_checks"] = {"authenticated_role":"lead", "portfolio_status":200,
                       "models":len(research["models"]), "benchmarks":len(research["benchmarks"])}
            step("Locked frontend install", [shutil.which("npm") or "npm", "ci", "--cache", str(ROOT/".cache/npm"),
                                             "--no-audit", "--no-fund"])
            step("TypeScript and production build", [shutil.which("npm") or "npm", "run", "build"])
            for command in ["validate", "report", "backup", "restore-test"]:
                step(command, cli+[command])
        finally:
            if (checkout / "data/demo/service.json").exists():
                step("Stop isolated service", cli+["stop"])
        result["passed"] = True
        (evidence / "clean-install.json").write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    main()
