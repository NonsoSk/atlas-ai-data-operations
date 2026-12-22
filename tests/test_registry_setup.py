from pathlib import Path
import os
import pytest
from scripts.setup_postgres import prepare


def test_two_credentials_are_stable_and_recover_interrupted_setup(tmp_path):
    folder=tmp_path/'private'
    prepare(folder)
    p=folder/'app-url'
    url=p.read_text()
    assert url != (folder/'owner-url').read_text()
    assert p.stat().st_size > 0
    assert (folder/'app-password').read_text() != (folder/'owner-password').read_text()
    if os.name!='nt':
        assert folder.stat().st_mode & 0o077 == 0
    p.unlink()
    prepare(folder)
    assert p.read_text() == url
    (folder/'app-password').unlink()
    prepare(folder)
    assert p.read_text() == url
    p.chmod(0o600)
    p.write_text('postgresql+pg8000://unexpected')
    with pytest.raises(ValueError,match='disagree'):
        prepare(folder)
