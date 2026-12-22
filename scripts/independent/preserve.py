"""Fingerprint the audited Git revision and preserved source databases without opening them for writing."""
import argparse
import ast
import hashlib
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[2]
REV = '22976eaf8a39d9900f81ccc8a040fa2a5179786f'
BASE = ROOT/'evidence/independent/baseline'

def fingerprint(path):
    with path.open('rb') as file:
        return {'bytes':path.stat().st_size, 'sha256':hashlib.file_digest(file,'sha256').hexdigest()}

def main():
    p = argparse.ArgumentParser()
    p.add_argument('--revision', default=REV)
    args = p.parse_args()
    tree = subprocess.check_output(['git','ls-tree','-r','-z',args.revision],cwd=ROOT)
    files = {}
    for entry in tree.decode().strip('\0').split('\0'):
        metadata, name = entry.split('\t',1)
        oid = metadata.split()[-1]
        data = subprocess.check_output(['git','cat-file','blob',oid],cwd=ROOT)
        row = {'git_blob':oid,'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()}
        if name.endswith('.py'):
            row['definitions'] = [n.name for n in ast.walk(ast.parse(data)) if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef,ast.ClassDef))]
        files[name] = row
    assets = ['data/full/baseline.sqlite','data/full/baseline.sqlite.evaluation.sqlite','data/demo/baseline.sqlite','data/world-v2-stress/atlas.sqlite','data/world-v2-stress/atlas.sqlite.evaluation.sqlite','data/independent-audit-preservation/atlas-original.bundle','data/independent-audit-preservation/original-receipts.tar']
    result = {'revision':args.revision, 'tracked':files, 'local':{name:fingerprint(ROOT/name) for name in assets if (ROOT/name).is_file()}}
    BASE.mkdir(exist_ok=True,parents=True)
    (BASE/'inventory.json').write_text(json.dumps(result,indent=2)+'\n')
    print(len(files),'original Git files and',len(result['local']),'local assets fingerprinted')
if __name__=='__main__':main()
