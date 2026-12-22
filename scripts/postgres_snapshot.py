"""Export an Atlas snapshot and optionally verify it in a fresh, private PostgreSQL cluster."""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from atlas.postgres_snapshot import SCHEMA,TOTALS,export,ident
from atlas.world import LABEL

def local_verify(folder,snapshot,receipt):
    """Own exactly one temporary cluster; never connect to a default service."""
    if os.name=="nt":
        raise RuntimeError("The isolated verifier requires POSIX peer authentication. Export works on Windows; see the PostgreSQL handover.")
    def program(name):
        path=folder/name if folder else shutil.which(name)
        if not path or not Path(path).is_file():
            raise FileNotFoundError("Missing PostgreSQL tool "+name+". Set --pg-bin to the PostgreSQL bin directory.")
        return str(path)
    def run(cmd):
        env={k:v for k,v in os.environ.items() if not k.startswith("PG")}
        result=subprocess.run(cmd,check=False,capture_output=True,text=True,env=env)
        if result.returncode:
            raise RuntimeError((result.stderr or result.stdout).strip()[-2400:])
        return result.stdout.strip()
    base="/private/tmp" if sys.platform=="darwin" else None
    with tempfile.TemporaryDirectory(prefix="atlas-pg-",dir=base) as temporary:
        directory=Path(temporary)
        cluster=directory/"cluster"
        socket_dir=directory/"socket"
        socket_dir.mkdir(mode=0o700)
        run([program("initdb"),"-D",str(cluster),"--auth-local=peer","--auth-host=scram-sha-256","--no-locale","--encoding=UTF8","--no-sync"])
        # Paths here are created by tempfile; shell-quote the pg_ctl option string.
        config=cluster/"postgresql.auto.conf"
        config.write_text("listen_addresses=''\nunix_socket_permissions=0700\nunix_socket_directories='"+str(socket_dir).replace("'","''")+"'\nshared_buffers='32MB'\n")
        ctl=[program("pg_ctl"),"-D",str(cluster)]
        started=False
        try:
            run(ctl+["-l",str(directory/"postgres.log"),"-w","start"])
            started=True
            psql=[program("psql"),"-X","-w","-h",str(socket_dir),"-p","5432","-d","postgres","-v","ON_ERROR_STOP=1"]
            run(psql+["-q","-f",str(snapshot.resolve())])
            queries=[(name,"SELECT count(*) FROM "+ident(name)) for name in receipt["row_counts"]]
            queries+=list(TOTALS.items())
            combined=" UNION ALL ".join(f"SELECT '{name}',({query})::text" for name,query in queries)
            output=run(psql+["-qAt","-F","\t","-c",f"SET search_path={SCHEMA},pg_catalog;"+combined])
            observed={s.split("\t")[0]:int(s.split("\t")[1]) for s in output.splitlines()}
            expected={**receipt["row_counts"],**receipt["economic_totals"]}
            differences={k:{"source":v,"target":observed.get(k)} for k,v in expected.items() if observed.get(k)!=v}
            version=run(psql+["-At","-c","SHOW server_version"])
            return {"server_version":version,"transport":"private Unix socket, peer authentication, TCP disabled",
                    "verified_relation_counts":len(receipt["row_counts"]),"verified_economic_totals":len(TOTALS),
                    "differences":differences,"passed":not differences}
        finally:
            if started:
                run(ctl+["-w","stop","-m","fast"])

def main():
    p=argparse.ArgumentParser()
    p.add_argument("database",type=Path)
    p.add_argument("output",type=Path)
    p.add_argument("--verify-local",action="store_true")
    p.add_argument("--pg-bin",type=Path)
    p.add_argument("--receipt",type=Path)
    args=p.parse_args()
    start=time.perf_counter()
    receipt=export(args.database,args.output)
    receipt.update(label=LABEL,export_seconds=round(time.perf_counter()-start,3))
    if args.verify_local:
        start=time.perf_counter()
        receipt["verification"]=local_verify(args.pg_bin,args.output,receipt)
        receipt["verification_seconds"]=round(time.perf_counter()-start,3)
    if args.receipt:
        args.receipt.parent.mkdir(parents=True,exist_ok=True)
        args.receipt.write_text(json.dumps(receipt,indent=2)+"\n")
    print(json.dumps(receipt,indent=2))
    return int(not receipt.get("verification",{}).get("passed",True))

if __name__=="__main__":sys.exit(main())
