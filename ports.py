"""Provider contracts. All adapters exchange plain data and relative file IDs."""
import os, importlib
from pathlib import Path
from typing import Protocol

BASE=Path(__file__).resolve().parent
ROOT=Path(os.getenv('COUPLE_HOME',BASE/'data')).resolve()
class Memory(Protocol):
    def save(self, record:dict)->None: ...
    def search(self, q:str)->list[dict]: ...
    def get(self, key:str)->dict: ...
    def remove(self,key:str)->None: ...

class Vision(Protocol):
    def describe(self, frame:Path)->str: ...

def adapter(name,default):
    module,cls=os.getenv('COUPLE_'+name,default).split(':')
    return getattr(importlib.import_module(module),cls)()

def store()->Memory:
    return adapter('MEMORY','local:SQLiteMemory')

