"""Standalone consumer of a delivered archive; does not import Atlas."""
import argparse,csv,hashlib,io,json,zipfile
from pathlib import Path
import pyarrow.parquet as pq

def consume(path):
    with zipfile.ZipFile(path) as z:
        expected={}
        for line in z.read('SHA256SUMS').decode().splitlines():
            digest,name=line.split('  ',1);expected[name]=digest
        assert set(expected)==set(z.namelist())-{'SHA256SUMS'},'Unlisted archive members'
        for name,digest in expected.items():
            with z.open(name) as f:assert hashlib.file_digest(f,'sha256').hexdigest()==digest,name
        rows=[json.loads(line) for line in z.open('records.jsonl')];csv_rows=list(csv.DictReader(io.TextIOWrapper(z.open('records.csv'),encoding='utf8')));parquet=pq.read_table(io.BytesIO(z.read('records.parquet'))).to_pylist()
        assert rows==parquet
        assert [int(r['task_id']) for r in csv_rows]==[r['task_id'] for r in rows] and len({r['task_id'] for r in rows})==len(rows)
        meta=json.loads(z.read('release.json'))
        assert all(x['passed'] for x in meta['checks'])
        return {'label':'Synthetic data • Portfolio simulation','release':meta['name'],'version':meta['version'],'records':len(rows),'formats':['CSV','JSONL','Parquet'],'verified_checksums':len(expected),'passed':True}
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('archive',type=Path);p.add_argument('--output',type=Path);a=p.parse_args();s=json.dumps(consume(a.archive),indent=2);print(s)
    if a.output:a.output.write_text(s+'\n')
