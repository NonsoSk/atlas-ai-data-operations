"""Exercise each existing public source family and independently solve its frozen archive input."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import sqlite3
import struct
import sys
import tempfile
import wave
import zipfile
from PIL import Image

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from scripts.independent.data_integrity import read_only,save_fresh
from atlas.op_seed import init_ops
from atlas.releases import freeze,audit_item,publish
from atlas.world_assets import task_source


def solve(source,read_media):
    if 'cells' in source:return f"{sum(source['cells'].values())/100:.2f} USD"
    if 'receipt' in source:return "A receipt is missing." if source['receipt']=='absent' else "The order lacks approval."
    if 'rows' in source:return f"{sum(r['approved']==1 for r in source['rows'])} eligible rows"
    if 'observations' in source:
        a,b=source['observations'];return f"{b['count']-a['count']:+d} observations"
    if 'frames' in source:return next(f['state'] for f in source['frames'] if f['action']=='save')
    if 'passages' in source:return "Procedure "+next(s for s in source['passages'] if s.startswith('§2.'))
    media=source['media']
    if isinstance(media,str):path=media.split('/')[-1];raw=read_media(path)
    else:
        path=media['path'];raw=read_media(path)
        assert hashlib.sha256(raw).hexdigest()==media['sha256']
    if path.endswith('.png'):
        image=Image.open(io.BytesIO(raw)).convert('RGB');bg=image.getpixel((0,0))
        points=[(x,y) for y in range(image.height) for x in range(image.width) if image.getpixel((x,y))!=bg]
        xs,ys=zip(*points);return f"region [{min(xs)},{min(ys)},{max(xs)},{max(ys)}]"
    with wave.open(io.BytesIO(raw)) as snd:
        rate=snd.getframerate()
        signal=[x[0] for x in struct.iter_unpack('<h',snd.readframes(snd.getnframes()))]
    active=[i for i,x in enumerate(signal) if abs(x)>50]
    return f"tone segment {round(min(active)*1000/rate)}–{round((max(active)+1)*1000/rate)} ms"


def verify(source_db,archive,receipt):
    with tempfile.TemporaryDirectory() as tmp:
        live=sqlite3.connect(Path(tmp)/'case.sqlite');live.row_factory=sqlite3.Row
        original=read_only(source_db);original.backup(live);original.close();init_ops(live)
        users={role:dict(live.execute("SELECT * FROM users WHERE role=? ORDER BY id LIMIT 1",(role,)).fetchone()) for role in ('lead','qa')}
        chosen={}
        candidates=live.execute("""SELECT w.*,a.answer,a.id attempt_id FROM work_items w JOIN projects p ON p.id=w.project_id
            JOIN attempts a ON a.id=(SELECT z.id FROM attempts z WHERE z.task_id=w.id ORDER BY z.attempt_no DESC LIMIT 1)
            WHERE w.project_id=1 AND w.domain_id=p.domain_id AND w.status='accepted' AND a.status='accepted' AND w.cohort!='Juniper'
            AND trim(a.evidence)!='' AND NOT EXISTS(SELECT 1 FROM op_items i WHERE i.task_id=w.id)
            AND NOT EXISTS(SELECT 1 FROM world_deliveries d WHERE d.attempt_id=a.id AND d.client_decision='returned') ORDER BY w.id""")
        for r in candidates:
            family=(r['template_id']-1)%8
            if family in chosen:continue
            visible=task_source(live,r)[1]
            value=solve(visible,lambda name:(ROOT/'fixtures/media'/name).read_bytes())
            if r['answer'].endswith('. '+value):chosen[family]=r['id']
            if len(chosen)==8:break
        assert len(chosen)==8
        rid=freeze(live,users['lead'],1,dict(name='Independent source family acceptance',scope='pilot',task_ids=list(chosen.values()),
            reason='Check all eight public synthetic source families in the shipping package.'))['id']
        for task in sorted(chosen.values()):
            audit_item(live,users['qa'],1,dict(record_id=rid,task_id=task,outcome='correct',reason='Recomputed the answer from the named public input.'))
        publish(live,users['lead'],1,dict(record_id=rid,reason='Every frozen source case and contractual gate passed the independent check.'))
        with archive.open('xb') as f:f.write(live.execute('SELECT package FROM op_releases WHERE id=?',(rid,)).fetchone()[0])
        live.close()
    with zipfile.ZipFile(archive) as z:
        cases=[]
        for line in z.read('records.jsonl').splitlines():
            row=json.loads(line);src=json.loads(z.read(row['source_path']))
            value=solve(src,z.read)
            assert json.loads(row['source_payload_json'])==src and row['answer'].endswith('. '+value)
            assert row['evidence'].strip()==src['source_reference']
            cases.append(dict(task_id=row['task_id'],family=row['title'].split(' · ')[0],source=row['source_path'],
                              locator=row['evidence'].strip(),decoded_answer=value,agrees=True))
        sums={name:sha for sha,name in (line.split('  ',1) for line in z.read('SHA256SUMS').decode().splitlines())}
        assert set(z.namelist())==set(sums)|{'SHA256SUMS'}
        assert all(hashlib.sha256(z.read(name)).hexdigest()==sha for name,sha in sums.items())
        save_fresh(receipt,dict(source=str(source_db),archive=str(archive),decoded_cases=cases,hashed_members=len(sums),all_members_match=True,
          selection='First eligible case with independently reproducible answer per family for verification of serialization. No quality rate estimated.'))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('source',type=Path);p.add_argument('archive',type=Path);p.add_argument('receipt',type=Path)
    a=p.parse_args();verify(a.source,a.archive,a.receipt)
