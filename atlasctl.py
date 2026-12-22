#!/usr/bin/env python3
"""Cross-platform entry point. Install locked Python dependencies once on a clean machine."""
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import venv
ROOT=Path(__file__).resolve().parent
if __name__=='__main__':
    py=ROOT/'.venv'/('Scripts/python.exe' if os.name=='nt' else 'bin/python')
    if sys.argv[1:2]==['doctor']:
        from atlas.cli import main
        raise SystemExit(main())
    if not py.exists() and not os.environ.get('ATLAS_SYSTEM_PYTHON'):
        if sys.version_info[:2]!=(3,14):
            raise SystemExit('Install Python 3.14 and rerun, or use Docker Compose.')
        venv.create(ROOT/'.venv',with_pip=True)
    if py.exists() and not os.environ.get('ATLAS_SYSTEM_PYTHON'):
        lock=ROOT/'requirements.lock'
        fingerprint=hashlib.sha256(lock.read_bytes()).hexdigest()
        stamp=ROOT/'.venv'/'atlas-lock.sha256'
        if not stamp.exists() or stamp.read_text()!=fingerprint:
            subprocess.run([str(py),'-m','pip','install','--disable-pip-version-check','-r',str(lock)],check=True)
            stamp.write_text(fingerprint)
    if py.exists() and Path(sys.prefix).resolve()!=py.parent.parent.resolve() and not os.environ.get('ATLAS_SYSTEM_PYTHON'):
        if os.name=='nt': raise SystemExit(subprocess.call([str(py),__file__,*sys.argv[1:]]))
        os.execv(str(py),[str(py),__file__,*sys.argv[1:]])
    from atlas.cli import main
    raise SystemExit(main())
