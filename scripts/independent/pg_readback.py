"""Content-level comparison of historical PostgreSQL COPY streams with the originating synthetic SQLite rows."""
import argparse
import hashlib
import itertools
import json
import re
from pathlib import Path
from data_integrity import read_only,save_fresh

ESCAPE=re.compile(r'\\(.)')
SPECIAL={'n':'\n','r':'\r','t':'\t','\\':'\\'}
def unpack(value,ty):
    if value==r'\N':return None
    if '\\' in value:value=ESCAPE.sub(lambda m:SPECIAL.get(m[1],m[1]),value)
    if ty=='INTEGER':return int(value)
    if ty=='REAL':return float(value)
    if ty=='BLOB':return bytes.fromhex(value[2:])
    return value

def verify(sql_path,source,receipt):
    c=read_only(source);data={};expected=json.loads(Path(receipt).read_text())
    tables={r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    safe=set(x[0] for x in c.execute("SELECT s.id FROM op_samples s JOIN op_speakers p ON p.id=s.speaker_id WHERE s.status='verified' AND p.consent_status='active'")) if 'op_samples' in tables else set()
    def eligible(name,row):
        if name=='op_samples':return row['id'] in safe
        if name in ('op_segments','op_sample_releases','op_language_decisions','op_language_reviews','op_language_lineage'):
            return row['sample_id'] in safe and ('parent_id' not in row.keys() or row['parent_id'] in safe or row['parent_id'] is None)
        if name=='dataset_members':
            return not json.loads(row['lineage']).get('sample_id') or json.loads(row['lineage'])['sample_id'] in safe
        return True
    with Path(sql_path).open('r',encoding='utf8',newline='') as f:
        for line in f:
            m=re.fullmatch(r'COPY "([a-z0-9_]+)" \((.*?)\) FROM STDIN;\n',line)
            if not m:continue
            name=m[1];cols=re.findall(r'"([a-z0-9_]+)"',m[2])
            schema=list(c.execute(f'pragma table_info("{name}")'))
            if [r['name'] for r in schema]!=cols:raise ValueError('Column mismatch '+name)
            order=','.join('"'+r['name']+'"' for r in sorted((r for r in schema if r['pk']),key=lambda r:r['pk']))
            q=f'SELECT * FROM "{name}"'+(' ORDER BY '+order if order else '')
            source_rows=(row for row in c.execute(q) if eligible(name,row))
            stream=(l.rstrip('\n').split('\t') for l in iter(f.__next__,'\\.\n'))
            different=n=0
            for left,right in itertools.zip_longest(source_rows,stream):
                n+=1
                if left is None or right is None:different+=1;continue
                actual=[unpack(v,r['type']) for v,r in zip(right,schema)]
                model=list(left)
                if name=='op_releases' and json.loads(left['manifest']).get('samples'):
                    doc=json.loads(left['manifest']);doc['samples']=[]
                    actual[cols.index('manifest')]=json.loads(actual[cols.index('manifest')]);model[cols.index('manifest')]=doc
                    model[cols.index('package')]=None
                if name=='op_speakers' and left['consent_status']!='active':
                    for i in ('alias','language','dialect','purpose'):model[cols.index(i)]='[withdrawn]'
                if name=='op_speaker_permissions' and not left['coverage_opt_in']:model[cols.index('coverage_group')]=None
                different+=model!=actual
            data[name]={'rows':n,'different':different,'receipt_rows':expected['row_counts'][name]}
    c.close()
    with Path(sql_path).open('rb') as f:sha=hashlib.file_digest(f,'sha256').hexdigest()
    return {'file':str(sql_path),'source':str(source),'sha256':sha,'registered_hash_matches':sha==expected['sha256'],
            'tables':data,'passed':sha==expected['sha256'] and set(data)==set(expected['row_counts']) and all(not x['different'] and x['rows']==x['receipt_rows'] for x in data.values())}

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('output');a=ap.parse_args()
    final=verify('data/pg-handover/final-demo.sql','data/pg-handover/final-demo.sqlite','evidence/world/postgres-final-demo.json')
    full=verify('data/pg-handover/full.sql','data/world-v2-full/atlas.sqlite','evidence/world/postgres-full.json')
    save_fresh(a.output,{'historical_governed_demo':final,'historical_full':full});print('passed',final['passed'],full['passed'])
