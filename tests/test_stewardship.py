import json
import sys
from pathlib import Path
from atlas import cli, runtime, operations
from atlas.op_common import utc, shift
from atlas.world import connect
from scripts.data_lifecycle import catalog
from scripts.schema_dictionary import GRAIN


def test_every_migrated_table_has_named_policy_and_grain(tmp_path):
    schema = json.loads((runtime.ROOT/'docs/schema-v1.json').read_text())
    published = json.loads((runtime.ROOT/'docs/data-lifecycle.json').read_text())
    assert catalog(schema) == published
    assert set(schema) == set(published) <= set(GRAIN)
    conn = connect(tmp_path/'schema.sqlite')
    for migration in sorted((runtime.ROOT/'migrations').glob('*.sql')):
        conn.executescript(migration.read_text())
    assert {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")} <= set(schema)
    conn.close()


def test_session_expiration_and_reset_boundaries(monkeypatch,tmp_path):
    monkeypatch.setattr(runtime,'DATA',tmp_path)
    active=runtime.prepare('operating','tiny')
    sibling=runtime.prepare('neighbor','tiny')
    for folder in (active,sibling):
        c=connect(folder/'atlas.sqlite')
        key='proof-of-namespace-lifecycle'
        c.execute("INSERT INTO world_meta(key,value) VALUES(?,?)",(key,folder.name))
        c.commit()
        c.close()
    c=connect(active/'atlas.sqlite')
    user=c.execute("SELECT user_id FROM op_accounts WHERE login='lead'").fetchone()[0]
    c.execute("INSERT INTO op_sessions VALUES(?,?,?)",('expired-digest',user,shift(utc(),hours=-1)))
    c.execute("INSERT INTO op_login_fail VALUES(?,1,?)",('expired-key',shift(utc(),minutes=-6)))
    operations.dispatch(c,'POST','/login',{},dict(login='lead',password=runtime.credentials(active)),None)
    assert c.execute("SELECT count(*) FROM op_sessions WHERE digest='expired-digest'").fetchone()[0]==0
    assert c.execute("SELECT count(*) FROM op_login_fail WHERE key='expired-key'").fetchone()[0]==0
    c.close()
    monkeypatch.setattr(sys,'argv',['atlasctl.py','reset-demo','--name','operating'])
    assert cli.main()==0
    for folder,expected in ((active,None),(sibling,'neighbor')):
        c=connect(folder/'atlas.sqlite')
        row=c.execute("SELECT value FROM world_meta WHERE key=?",(key,)).fetchone()
        assert (row[0] if row else None)==expected
        c.close()
