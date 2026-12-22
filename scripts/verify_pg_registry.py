"""Exercise the opt-in registry on an entirely private native PostgreSQL cluster."""
import argparse
from contextlib import contextmanager
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

from sqlalchemy.engine import URL

ROOT = Path(__file__).resolve().parents[1]


@contextmanager
def private_cluster(pg_bin=None):
    if os.name == "nt":
        raise RuntimeError("This isolated verifier requires POSIX Unix sockets and peer authentication.")
    import pwd
    user = pwd.getpwuid(os.geteuid()).pw_name
    def binary(name):
        path = Path(pg_bin) / name if pg_bin else shutil.which(name)
        if not path or not Path(path).is_file():
            raise FileNotFoundError(f"Missing {name}. Pass --pg-bin with the PostgreSQL binary directory.")
        return str(path)
    env = {k:v for k,v in os.environ.items() if not k.startswith("PG")}
    def execute(cmd):
        result = subprocess.run(cmd, env=env, capture_output=True, text=True, timeout=90)
        if result.returncode:
            raise RuntimeError(f"{Path(cmd[0]).name} failed: "+(result.stderr or result.stdout)[-800:])
    base = "/private/tmp" if sys.platform == "darwin" else None
    with tempfile.TemporaryDirectory(prefix="atlas-reg-",dir=base) as tmp:
        directory = Path(tmp)
        cluster = directory / "cluster"
        sock = directory / "s"
        sock.mkdir(mode=0o700)
        execute([binary("initdb"), "-D", str(cluster), "--no-locale", "--encoding=UTF8", "--no-sync",
                 "--auth-local=peer", "--auth-host=scram-sha-256", "--username", user])
        (cluster/"postgresql.auto.conf").write_text("listen_addresses=''\nunix_socket_permissions=0700\n"
            "shared_buffers='24MB'\nunix_socket_directories='"+str(sock).replace("'","''")+"'\n")
        ctl = [binary("pg_ctl"), "-D", str(cluster)]
        try:
            execute(ctl+["-l",str(directory/"postgres.log"),"-w","start"])
            yield URL.create("postgresql+pg8000", username=user, database="postgres",
                             query={"unix_sock":str(sock/".s.PGSQL.5432")}).render_as_string(hide_password=False)
        finally:
            if (cluster/"postmaster.pid").exists():
                execute(ctl+["-w","stop","-m","fast"])


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pg-bin",type=Path)
    parser.add_argument("--receipt",type=Path,default=ROOT/"evidence/world/postgres-release-registry.json")
    parser.add_argument("--http",action="store_true",help="Also verify the actual signed HTTP download service.")
    parser.add_argument("--http-receipt",type=Path,default=ROOT/"evidence/world/postgres-release-http.json")
    args=parser.parse_args()
    started=time.perf_counter()
    with private_cluster(args.pg_bin) as url, tempfile.TemporaryDirectory(prefix="atlas-registry-checks-") as tmp:
        stage=Path(tmp)/"registry.json"
        env={k:v for k,v in os.environ.items() if k not in ("ATLAS_PG_REGISTRY_URL","ATLAS_PG_REGISTRY_URL_FILE")}
        env.update(ATLAS_TEST_PG_REGISTRY_URL=url,ATLAS_TEST_PG_REGISTRY_RECEIPT=str(stage))
        target=["tests/test_pg_registry.py"]
        if args.http:
            target.append("tests/test_pg_downloads.py::test_live_postgres_download_service")
            env["ATLAS_TEST_PG_HTTP_RECEIPT"]=str(Path(tmp)/"http.json")
        subprocess.run([sys.executable,"-m","pytest","-q",*target],cwd=ROOT,env=env,check=True)
        receipt=json.loads(stage.read_text())
        if args.http:
            args.http_receipt.parent.mkdir(parents=True,exist_ok=True)
            args.http_receipt.write_text(Path(env["ATLAS_TEST_PG_HTTP_RECEIPT"]).read_text())
    receipt.update(label="Synthetic data • Portfolio simulation",transport="Private Unix socket; TCP disabled",elapsed_seconds=round(time.perf_counter()-started,3))
    args.receipt.parent.mkdir(parents=True,exist_ok=True)
    args.receipt.write_text(json.dumps(receipt,indent=2)+"\n")
    print(f"Verified PostgreSQL registry. Receipt: {args.receipt}")


if __name__=="__main__":
    main()
