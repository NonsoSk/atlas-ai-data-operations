import sqlite3
from pathlib import Path
from atlas import jobs
from atlas.runtime import namespace
import pytest

def queue_db():
    c=sqlite3.connect(':memory:');c.row_factory=sqlite3.Row
    c.executescript('PRAGMA foreign_keys=on; CREATE TABLE projects(id INTEGER PRIMARY KEY); CREATE TABLE users(id INTEGER PRIMARY KEY); INSERT INTO projects VALUES(1); INSERT INTO users VALUES(7);')
    jobs.init_jobs(c);return c

def test_retried_job_has_one_identity_and_recovers_lease():
    c=queue_db(); a=jobs.enqueue(c,1,7,'validate','retry',{});b=jobs.enqueue(c,1,7,'validate','retry',{})
    assert a['id']==b['id']
    with pytest.raises(ValueError):jobs.enqueue(c,1,7,'report','retry',{})
    first=jobs.claim(c,-1);second=jobs.claim(c);assert second['tries']==2 and first['token']!=second['token']
    assert not jobs.cancel(c,b['id'],999)
    assert jobs.cancel(c,b['id'],7) and jobs.claim(c) is None

def test_namespace_cannot_escape_data_directory():
    for n in ('../demo','/demo','a/b','other.sqlite',''):
        with pytest.raises(ValueError):namespace(n)

def test_stop_preserves_identity_when_loopback_cannot_verify_process(tmp_path,monkeypatch):
    import json
    import os
    from atlas import cli
    file=tmp_path/'service.json'
    file.write_text(json.dumps({'pid':os.getpid(),'port':18765,'instance':'expected'}))
    for response in ({},{'instance':'another'}):
        monkeypatch.setattr(cli,'probe',lambda port:response)
        with pytest.raises(ValueError,match='retained'):
            cli.stop(tmp_path)
        assert file.exists()
