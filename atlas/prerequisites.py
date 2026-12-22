"""Memory diagnostics for the bootstrap CLI, including hosts without Python dependencies."""
import ctypes
import os
from pathlib import Path
import platform
import re
import subprocess

def memory():
    try:
        from psutil import virtual_memory
        info=virtual_memory()
        return info.total,info.available
    except (ImportError,OSError):
        pass
    try:
        if platform.system()=='Darwin':
            total=int(subprocess.check_output(['sysctl','-n','hw.memsize'],text=True))
            stats=subprocess.check_output(['vm_stat'],text=True)
            pages=int(re.search(r'page size of (\d+) bytes',stats)[1])
            available=sum(int(n) for n in re.findall(r'Pages (?:free|inactive|speculative):\s*(\d+)',stats))
            return total,pages*available
        if os.name=='nt':
            class Status(ctypes.Structure):
                _fields_=[('length',ctypes.c_uint32),('load',ctypes.c_uint32)]+[(name,ctypes.c_uint64) for name in
                    ('total','available','total_page','available_page','total_virtual','available_virtual','extended_virtual')]
            info=Status();info.length=ctypes.sizeof(info)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(info)):return info.total,info.available
        if Path('/proc/meminfo').is_file():
            mem=dict(re.findall(r'^(MemTotal|MemAvailable):\s+(\d+)',Path('/proc/meminfo').read_text(),re.M))
            return int(mem['MemTotal'])*1024,int(mem['MemAvailable'])*1024
    except (OSError,ValueError,KeyError,TypeError,subprocess.SubprocessError):
        pass
    return None,None
