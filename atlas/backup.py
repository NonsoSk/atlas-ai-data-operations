"""Self-contained operating backups include the files offered for completed job downloads."""
from contextlib import closing
import hashlib
import os
from pathlib import Path
import sqlite3
import tempfile

from .runtime import copy_db

DOWNLOADS = {
    'report': ('executive-report.pdf','client-update.md','incident-review.md','report-data.json'),
    'benchmark': ('benchmark.json','benchmark-replays.zip'),
    'simulate': ('simulations.json',),
    'train': ('model-card.json','intent-card.json'),
}
CHUNK = 256 * 1024

def filenames(kind):
    return (*DOWNLOADS.get(kind, ()), 'result.json')

def _expected(con):
    for job_id, attempt, kind in con.execute("SELECT id,tries,kind FROM app_jobs WHERE status='complete' ORDER BY id"):
        for name in filenames(kind):
            yield job_id, attempt, name

def create(db, dest):
    dest.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent,prefix='.atlas-backup-') as tmp:
        stage=Path(tmp)/'snapshot.sqlite'
        copy_db(db,stage)
        with closing(sqlite3.connect(stage)) as con:
            con.execute('DROP TABLE IF EXISTS atlas_backup_files')
            con.execute('CREATE TABLE atlas_backup_files(job_id INTEGER, attempt INTEGER, name TEXT, sha TEXT, content BLOB, UNIQUE(job_id,attempt,name))')
            for job,attempt,name in _expected(con):
                path=db.parent/'jobs'/str(job)/str(attempt)/name
                with path.open('rb') as source:
                    size=path.stat().st_size
                    row=con.execute('INSERT INTO atlas_backup_files VALUES(?,?,?,NULL,zeroblob(?))',(job,attempt,name,size)).lastrowid
                    identity=hashlib.sha256()
                    with closing(con.blobopen('atlas_backup_files','content',row,readonly=False)) as target:
                        while block:=source.read(CHUNK):
                            target.write(block);identity.update(block)
                    con.execute('UPDATE atlas_backup_files SET sha=? WHERE rowid=?',(identity.hexdigest(),row))
            con.commit()
            if con.execute('PRAGMA integrity_check').fetchone()[0]!='ok':raise ValueError('Backup integrity check failed.')
        stage.chmod(0o600)
        os.replace(stage,dest)

def inspect_or_restore(backup, folder=None):
    """Verify every referenced file. Optionally restore into a matching operating database."""
    with closing(sqlite3.connect(backup.resolve().as_uri()+'?mode=ro',uri=True)) as con:
        if not con.execute("SELECT 1 FROM sqlite_master WHERE name='atlas_backup_files'").fetchone():
            if folder:raise ValueError('Legacy database-only backup has no job artifacts.')
            return {'coverage':'legacy database only','files':0}
        keys=set(_expected(con))
        rows={(job,attempt,name):(row,sha) for row,job,attempt,name,sha in con.execute('SELECT rowid,job_id,attempt,name,sha FROM atlas_backup_files')}
        if keys!=rows.keys():raise ValueError('Backup artifact inventory differs from completed jobs.')
        if folder:
            with closing(sqlite3.connect((folder/'atlas.sqlite').as_uri()+'?mode=ro',uri=True)) as live:
                job_query="SELECT id,project_id,owner,request_key,tries,result FROM app_jobs WHERE status='complete' ORDER BY id"
                if list(live.execute(job_query))!=list(con.execute(job_query)):raise ValueError('Restore the matching operating database first.')
        for (job,attempt,name),(row,expected) in rows.items():
            with closing(con.blobopen('atlas_backup_files','content',row,readonly=True)) as source:
                calculated=hashlib.sha256()
                while block:=source.read(CHUNK):calculated.update(block)
                if calculated.hexdigest()!=expected:
                    raise ValueError(f'Damaged job artifact {job}/{attempt}/{name}.')
                if not folder:continue
                dest=folder/'jobs'/str(job)/str(attempt)/name
                if dest.exists():
                    with dest.open('rb') as existing:
                        if hashlib.file_digest(existing,'sha256').hexdigest()!=expected:raise ValueError(f'Conflicting existing job artifact {job}/{attempt}/{name}.')
                    continue
                dest.parent.mkdir(parents=True,exist_ok=True)
                source.seek(0)
                with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
                    stage=Path(tmp)/'artifact'
                    with stage.open('wb') as output:
                        while block:=source.read(CHUNK):output.write(block)
                    os.replace(stage,dest)
        return {'coverage':'completed job downloads','files':len(keys)}
