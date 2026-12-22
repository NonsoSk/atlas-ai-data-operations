"""Freeze only public task inputs; never read protected evaluation or worker data."""
from functools import lru_cache
import hashlib
import json
from .world import ROOT

PUBLIC_KEYS={'case','file','instruction','text','currency','units','cells','receipt','approval','policy','rows','observations',
             'passages','candidates','schema_version','source_reference','frames','duration_ms'}
SHARED_MEDIA={'inspection.png','signal.wav'}

@lru_cache(maxsize=2)
def shared_digest(name):
    return hashlib.sha256((ROOT/'fixtures/media'/name).read_bytes()).hexdigest()

def freeze_source(task_id,title,template_id,authored,config,templates):
    if authored:
        material=json.loads(authored)
    elif template_id in templates:
        from .world_assets import public_case_source
        material=public_case_source(task_id,title,templates[template_id],config)[1]
    else:
        material={'file':'task-instruction.txt','instruction':title}
    source={k:v for k,v in material.items() if k in PUBLIC_KEYS}
    media=material.get('media','').split('/')[-1]
    if media in SHARED_MEDIA:
        source['media']={'path':'sources/shared/'+media,'sha256':shared_digest(media)}
    return json.dumps(source,ensure_ascii=False,sort_keys=True,separators=(',',':'))
