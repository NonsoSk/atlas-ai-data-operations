"""Bounded-batch package assembly and immutable SQLite BLOB storage."""
import csv
import hashlib
import json
from contextlib import closing
from itertools import islice
from pathlib import Path
import shutil
import tempfile
import zipfile

from .op_common import js,need,clock

CHUNK=256*1024

def _digest(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def write_package(c,r,checks):
    import pyarrow as pa
    import pyarrow.parquet as pq
    manifest=json.loads(r['manifest'])
    with tempfile.TemporaryDirectory(prefix='atlas-package-') as tmp:
        root=Path(tmp);files=root/'files';files.mkdir()
        def stored(name,content):
            f=files/name;f.parent.mkdir(parents=True,exist_ok=True);f.write_bytes(content.encode('utf8') if isinstance(content,str) else content)
        rows=iter(c.execute('SELECT record_json FROM op_items WHERE release_id=? ORDER BY task_id',(r['id'],)))
        with (files/'records.jsonl').open('w',encoding='utf8',newline='') as jsonl,(files/'records.csv').open('w',encoding='utf8',newline='') as cf:
            writer=None;parquet=None
            try:
                while batch:=list(islice(rows,512)):
                    objects=[json.loads(x[0]) for x in batch]
                    if writer is None:
                        writer=csv.DictWriter(cf,fieldnames=list(objects[0]));writer.writeheader()
                        stored('schema.json',js({k:type(v).__name__ for k,v in objects[0].items()}))
                        parquet=pq.ParquetWriter(files/'records.parquet',pa.Table.from_pylist(objects).schema)
                    for obj in objects:
                        if "source_payload_json" in obj:
                            public=json.loads(obj["source_payload_json"])
                            source_name=f"sources/task-{obj['task_id']}.json"
                            need(obj["source_path"]==source_name,"Source reference disagrees with frozen task.",409)
                            stored(source_name,obj["source_payload_json"])
                            media=public.get("media")
                            if media:
                                from .release_sources import SHARED_MEDIA,ROOT
                                name=Path(media["path"]).name
                                need(name in SHARED_MEDIA and media["path"]=="sources/shared/"+name,"Unknown shared source artifact.",409)
                                raw=(ROOT/'fixtures/media'/name).read_bytes()
                                need(hashlib.sha256(raw).hexdigest()==media["sha256"],"The frozen source artifact changed.",409)
                                if not (files/media["path"]).exists():stored(media["path"],raw)
                        jsonl.write(js(obj)+'\n')
                        writer.writerow({k:("'"+v if isinstance(v,str) and v.lstrip().startswith(('=','+','-','@','\t','\r')) else v) for k,v in obj.items()})
                    parquet.write_table(pa.Table.from_pylist(objects,schema=parquet.schema))
            finally:
                if parquet:parquet.close()
        stored('release.json',js(dict(name=r['name'],version=r['version'],frozen_at=r['frozen_at'],checks=checks,manifest=manifest)))
        stored('language.jsonl',''.join(js(s)+'\n' for s in manifest['samples']))
        stored('README.md','Synthetic data • Portfolio simulation\nLoad records.jsonl as UTF-8 JSON Lines and verify SHA256SUMS before use.\n')
        stored('DATASET_CARD.md','Synthetic data • Portfolio simulation\n\n'+manifest['audit_plan']+'\nUnit: one accepted attempt per distinct work item. Template groups determine splits. Linguistic review decisions in this simulation concern synthetic fixtures.\n')
        stored('release-notes.txt',r['notes']+'\nFeedback and subsequent versions are tracked separately.')
        with (files/'previous-client-rejections.json').open('w',encoding='utf8') as prior:
            prior.write('[');first=True
            for row in c.execute("SELECT task_id,feedback FROM op_items WHERE release_id=? AND client_decision='rejected' ORDER BY task_id",(r['parent_id'],)):
                prior.write(('' if first else ',')+js(dict(row)));first=False
            prior.write(']')
        for sample in manifest['samples']:
            if sample.get('audio'):
                audio=c.execute('SELECT data FROM op_audio WHERE sample_id=?',(sample['id'],)).fetchone()
                need(audio and hashlib.sha256(audio[0]).hexdigest()==sample['audio']['sha256'],'Frozen audio differs from its manifest.',409)
                dest=Path(sample['audio']['path']);need(not dest.is_absolute() and '..' not in dest.parts,'Invalid audio member path.');stored(dest,audio[0])
        paths=sorted(p for p in files.rglob('*') if p.is_file())
        stored('SHA256SUMS',''.join(_digest(p)+'  '+p.relative_to(files).as_posix()+'\n' for p in paths))
        archive=root/'release.zip'
        with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED,allowZip64=True) as z:
            for src in sorted([*paths,files/'SHA256SUMS']):
                info=zipfile.ZipInfo(src.relative_to(files).as_posix(),date_time=(2026,12,1,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED
                with src.open('rb') as reader,z.open(info,'w',force_zip64=True) as target:shutil.copyfileobj(reader,target,CHUNK)
        size=archive.stat().st_size;checksum=_digest(archive)
        c.execute("UPDATE op_releases SET package=zeroblob(?),sha256=? WHERE id=? AND status='frozen'",(size,checksum,r['id']))
        with archive.open('rb') as reader,closing(c.blobopen('op_releases','package',r['id'],readonly=False)) as target:
            while block:=reader.read(CHUNK):target.write(block)
        c.execute("UPDATE op_releases SET status='published',published_at=? WHERE id=?",(clock(c),r['id']))
        return checksum
