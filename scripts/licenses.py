import json,sys
from importlib.metadata import distribution
from pathlib import Path
root=Path(__file__).resolve().parents[1];lines=['# Dependency licenses','','Direct and transitive application packages from the installed lockfiles. Check the upstream license files when redistributing.','','| Package | Locked version | Declared license |','|---|---|---|']
for row in (root/'requirements.lock').read_text().splitlines():
    if row.startswith('#') or not row:continue
    name,v=row.split('==');m=distribution(name).metadata;l=m.get('License-Expression') or next((c.split(' :: ')[-1] for c in m.get_all('Classifier',[]) if c.startswith('License ::')),None) or (m.get('License') or 'See package license').splitlines()[0][:110];lines.append(f'| {name} | {v} | {l} |')
for path,pkg in json.loads((root/'package-lock.json').read_text())['packages'].items():
    if not path:continue
    name=path.split('node_modules/')[-1];lines.append(f'| {name} | {pkg.get("version","")} | {pkg.get("license","See package license")} |')
(root/'docs/dependency-licenses.md').write_text('\n'.join(lines)+'\n')
