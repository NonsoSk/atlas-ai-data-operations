"""Prepare private owner and application credentials for the optional local Compose stack."""
import os
from pathlib import Path
import secrets
import sys
from urllib.parse import quote, unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from atlas.runtime import atomic_text, named_lock


def prepare(folder):
    folder.mkdir(parents=True, exist_ok=True)
    if os.name != "nt":
        folder.chmod(0o700)
    with named_lock(folder, "credentials"):
        paths = [folder / name for name in ("owner-password", "app-password", "owner-url", "app-url")]
        for role, password_path, url_path in [("atlas_registry_owner",paths[0],paths[2]),
                                              ("atlas_registry_app",paths[1],paths[3])]:
            existing_url=url_path.read_text().strip() if url_path.exists() else None
            if password_path.exists():
                pw=password_path.read_text().strip()
            elif existing_url:
                pw=unquote(urlsplit(existing_url).password or "")
            else:
                pw=secrets.token_urlsafe(36)
            url=f"postgresql+pg8000://{role}:{quote(pw,safe='')}@registry:5432/atlas_release"
            if not pw or (existing_url is not None and existing_url != url):
                raise ValueError("Registry credentials disagree. Restore the matching private credential files.")
            if not password_path.exists():
                atomic_text(password_path,pw+"\n",private=True)
            if not url_path.exists():
                atomic_text(url_path,url+"\n",private=True)
        # Compose mounts individual files for different container UIDs. The private
        # parent is the host access boundary; only the designated service sees its mount.
        if os.name != "nt":
            for file in paths:
                file.chmod(0o444)


if __name__ == "__main__":
    try:
        prepare(ROOT/"data/compose-registry")
        print("Private registry credentials are ready in data/compose-registry.")
    except (OSError, ValueError) as error:
        raise SystemExit(str(error))
