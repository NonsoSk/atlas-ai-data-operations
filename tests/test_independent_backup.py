from pathlib import Path
import sqlite3
import pytest
from atlas.backup import create,inspect_or_restore

def test_operating_backup_keeps_downloads_when_job_directory_is_lost(tmp_path):
    db=tmp_path/'atlas.sqlite'
    with sqlite3.connect(db) as c:
        c.execute('CREATE TABLE app_jobs(id,project_id,owner,request_key,tries,result,status,kind)')
        c.execute("INSERT INTO app_jobs VALUES(3,1,9,'unique-key',1,'{}','complete','validate')")
    job=tmp_path/'jobs/3/1/result.json'
    job.parent.mkdir(parents=True)
    original=b'{"source":"independent recovery fixture"}'
    job.write_bytes(original)
    backup=tmp_path/'backup.sqlite'
    create(db,backup)
    assert inspect_or_restore(backup)['files']==1
    job.unlink()
    with pytest.raises(FileNotFoundError):create(db,backup)
    inspect_or_restore(backup,tmp_path)
    assert job.read_bytes()==original
    job.write_bytes(b'different existing data')
    with pytest.raises(ValueError,match='Conflicting'):inspect_or_restore(backup,tmp_path)
    assert job.read_bytes()==b'different existing data'
