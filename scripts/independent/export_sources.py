"""Independent external consumer for engineering samples, client datasets and source fixtures."""
import argparse
import csv
import hashlib
import io
import json
import sqlite3
import wave
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path
import pyarrow.parquet as pq
from PIL import Image
from data_integrity import read_only,save_fresh

ROOT=Path(__file__).resolve().parents[2]


def normalize_csv(raw,examples):
    out=[]
    for row in csv.DictReader(io.StringIO(raw.decode('utf8'))):
        out.append({k:(int(v) if type(examples[k]) is int else float(v) if type(examples[k]) is float else v) for k,v in row.items()})
    return out


def formats(csv_file,json_file,pq_file):
    records=[json.loads(line) for line in json_file.splitlines()]
    columnar=pq.read_table(io.BytesIO(pq_file)).to_pylist()
    tabular=normalize_csv(csv_file,records[0]) if records else []
    return records,dict(rows=len(records),field_count=len(records[0]) if records else 0,
                        csv_row_content_matches=tabular==records,parquet_row_content_matches=columnar==records)


def audit(release_path=None,engineering=None,locator_source=None):
    root=Path(engineering) if engineering else ROOT/'fixtures/sample-v1'
    manifest=json.loads((root/'manifest.json').read_text())
    records,checks=formats(*[(root/('attempts-v1.'+ext)).read_bytes() for ext in ('csv','jsonl','parquet')])
    db=read_only(ROOT/'data/world-v2-demo/atlas.sqlite')
    source_rows=[dict(r) for r in db.execute("""SELECT a.id attempt_id,w.id task_id,p.name project,d.name domain,a.submitted_at,a.attempt_no,
      a.status,a.active_minutes,a.evidence source,a.answer FROM attempts a JOIN work_items w ON w.id=a.task_id
      JOIN projects p ON p.id=w.project_id JOIN domains d ON d.id=w.domain_id ORDER BY a.id LIMIT ?""",(len(records),))]
    source=json.loads(db.execute('select payload from world_manifest').fetchone()[0])
    checks.update(source_rows_compared=len(source_rows),original_data_matches=source_rows==records,
           invalid_checksum_files=[n for n,h in manifest['sha256'].items() if hashlib.sha256((root/n).read_bytes()).hexdigest()!=h],
           source_matches_sha256=source['content_sha256'],source_identified_in_manifest=source['content_sha256'] in json.dumps(manifest))
    db.close()
    out={'engineering_sample':checks}
    release=Path(release_path).resolve() if release_path else ROOT/'evidence/browser/release.zip'
    with zipfile.ZipFile(release) as z:
        contents=z.namelist()
        rec,meta=formats(*[z.read('records.'+ext) for ext in ('csv','jsonl','parquet')])
        distinct=set(r['task_id'] for r in rec)
        hashes={name:sha for sha,name in (line.split('  ',1) for line in z.read('SHA256SUMS').decode().splitlines())}
        m=json.loads(z.read('release.json'))
        src={r['source_identity'].removeprefix('asset:') for r in rec if r['source_identity'].startswith('asset:')}
        meta.update(archive=str(release.relative_to(ROOT)),archive_sha256=hashlib.sha256(release.read_bytes()).hexdigest(),
                    member_count=len(contents),hash_inventory_complete=set(hashes)|{'SHA256SUMS'}==set(contents),
                    bad_hashes=[name for name,sha in hashes.items() if hashlib.sha256(z.read(name)).hexdigest()!=sha],
                    version=m['version'],scope=m['manifest']['scope'],checks_all_pass=all(x['passed'] for x in m['checks']),
                    distinct_tasks=len(distinct),expected_approval_counts_match=all(len(json.loads(r['approval_ids_json']))==r['approvals'] for r in rec),
                    source_assets=sorted(src),source_assets_present=[n for n in src if n in contents],members=contents,
                    source_row_examples=rec[:2],embedded_source_payload=any(k in rec[0] for k in ('source','source_payload','source_payload_json','cells','raw_inputs')),
                    digests_including_origin=sorted(k for k in m['manifest'] if 'source' in k or 'hash' in k))
        if rec and 'source_path' in rec[0]:
            inputs=[json.loads(z.read(r['source_path'])) for r in rec]
            meta['pinned_source_files_match_records']=all(src==json.loads(r['source_payload_json']) for r,src in zip(rec,inputs))
            for row,src in zip(rec,inputs):
                if src.get('cells'):
                    cents=sum(src['cells'].values());meta['recomputed_invoice_minor_units']=cents
                    meta['invoice_independently_matches']=row['answer'] in (str(cents),f'{cents/100:.2f} USD') or row['answer'].endswith(f'{cents/100:.2f} USD')
        out['downloaded_package']=meta
    f=ROOT/'fixtures/media'
    image=Image.open(f/'inspection.png').convert('RGB')
    background=image.getpixel((0,0));pixels=[(x,y) for x in range(image.width) for y in range(image.height) if image.getpixel((x,y))!=background]
    with wave.open(str(f/'signal.wav')) as sound:
        import array
        pcm=array.array('h',sound.readframes(sound.getnframes()))
        active=[i for i,v in enumerate(pcm) if abs(v)>50]
        audio=dict(sample_rate=sound.getframerate(),channels=sound.getnchannels(),length_ms=round(len(pcm)/sound.getframerate()*1000),
                   first_nonzero_ms=round(1000*active[0]/sound.getframerate(),2),last_nonzero_ms=round(1000*active[-1]/sound.getframerate(),2))
    finance=list(csv.DictReader((f/'invoice.csv').open()))
    if (f/'inventory.sqlite').is_file():
        inv=read_only(f/'inventory.sqlite')
    else:
        inv=sqlite3.connect(":memory:")
        inv.execute("CREATE TABLE inventory(case_id INTEGER,row_id INTEGER,approved INTEGER,PRIMARY KEY(case_id,row_id))")
        with (f/'inventory.csv').open(newline="") as source:
            saved=csv.DictReader(source)
            inv.executemany("INSERT INTO inventory VALUES(?,?,?)",
                            ((int(r["case_id"]),int(r["row_id"]),int(r["approved"])) for r in saved))
        inv.execute("PRAGMA query_only=ON")
    out['fixture_readback']={'files':sorted(x.name for x in f.iterdir()),'invoice_case_count':len(set(r['case'] for r in finance)),
        'invoice_row_count':len(finance),'invoice_source_line_numbers':sorted({int(r['line']) for r in finance}),
        'query_cases':inv.execute('select count(distinct case_id) from inventory').fetchone()[0],
        'query_row_id_range':list(inv.execute('SELECT min(row_id),max(row_id) FROM inventory').fetchone()),
        'chart_text':[t.text for t in ET.parse(f/'trend.svg').iter() if t.tag.endswith('text')],
        'screen_sequence':json.loads((f/'actions.json').read_text())['frames'],'audio':audio,
        'image_size':image.size,'detected_region':[min(x for x,y in pixels),min(y for x,y in pixels),max(x for x,y in pixels),max(y for x,y in pixels)],
        'text_sections':sum('Procedure §' in l for l in (f/'policy.txt').read_text().splitlines())}
    inv.close()
    path=Path(locator_source) if locator_source else ROOT/'data/full/baseline.sqlite'
    full=read_only(path)
    version=json.loads(full.execute("SELECT value FROM world_meta WHERE key='generator_config'").fetchone()[0])['generator_version']
    invalid=("trim(a.evidence) NOT LIKE 'invoice.csv#case=%;cells=B2:B3'" if version>=4
             else "CAST(substr(a.evidence,instr(a.evidence,';line=')+6) AS INTEGER) NOT IN (1,2)")
    out['source_locators']=dict(full.execute(f"""SELECT COUNT(*) invoice_attempts_with_source,
      sum({invalid}) locators_without_case_invoice_line FROM attempts a WHERE a.tool='spreadsheet' AND trim(a.evidence)!=''""").fetchone())
    out['source_locators'].update(source=str(path),generator_version=version)
    full.close()
    out['interpretation']="CSV, JSONL, Parquet, the archive inventory and its frozen source (when present) were decoded independently. The engineering sample is always compared with its registered v2 demo baseline."
    return out

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('receipt');ap.add_argument('--release');ap.add_argument('--engineering');ap.add_argument('--locator-source')
    a=ap.parse_args();save_fresh(a.receipt,audit(a.release,a.engineering,a.locator_source))
