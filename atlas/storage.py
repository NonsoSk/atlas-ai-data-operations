"""Small object-storage contract used by job artifacts. No network service is required."""
import hashlib
import mimetypes
import os
from pathlib import Path,PurePosixPath
from typing import BinaryIO,Protocol
import tempfile

class ArtifactStore(Protocol):
    def put(self,key:str,body:BinaryIO)->dict: ...
    def head(self,key:str)->dict: ...
    def open(self,key:str)->BinaryIO: ...

class LocalArtifactStore:
    def __init__(self,root):
        self.root=Path(root).resolve()
    def _path(self,key):
        parts=PurePosixPath(key)
        if not key or parts.is_absolute() or '..' in parts.parts or '\\' in key:raise ValueError('Invalid object key')
        path=(self.root/parts).resolve()
        if not path.is_relative_to(self.root):raise ValueError('Object is outside this store')
        return path
    def put(self,key,body):
        dest=self._path(key);dest.parent.mkdir(parents=True,exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=dest.parent,delete=False) as target:
            temp=Path(target.name)
            try:
                while block:=body.read(262144):target.write(block)
            except BaseException:
                target.close();temp.unlink(missing_ok=True);raise
        os.replace(temp,dest)
        return self.head(key)
    def head(self,key):
        path=self._path(key)
        with path.open('rb') as f:checksum=hashlib.file_digest(f,'sha256').hexdigest()
        return {'key':key,'size':path.stat().st_size,'sha256':checksum,'mime':mimetypes.guess_type(path.name)[0] or 'application/octet-stream'}
    def open(self,key):
        return self._path(key).open('rb')
    def chunks(self,key):
        with self.open(key) as f:
            while block:=f.read(262144):yield block
