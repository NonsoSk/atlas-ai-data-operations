"""Freeze installed transitive packages reachable from explicit project requirements."""
from importlib.metadata import distribution
from packaging.requirements import Requirement
from packaging.utils import canonicalize_name
from pathlib import Path
from platform import python_version
requested='fastapi uvicorn pytest httpx pyarrow reportlab sqlalchemy alembic numpy scipy scikit-learn pandas openpyxl pillow psutil pg8000'.split()
stack=requested[:]; found={}
while stack:
    name=canonicalize_name(stack.pop())
    if name in found: continue
    pkg=distribution(name); found[name]=pkg.version
    for spec in pkg.requires or ():
        req=Requirement(spec)
        if req.marker is None or req.marker.evaluate(): stack.append(req.name)
target=Path(__file__).resolve().parents[1]/'requirements.lock'
target.write_text('# Python '+python_version()+' native verification environment\n'+'\n'.join(f'{n}=={v}' for n,v in sorted(found.items()))+'\n')
