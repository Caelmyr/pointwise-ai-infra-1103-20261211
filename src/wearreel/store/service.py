"""Atomic copy-on-write shelf units with independent per-shelf locking."""
from contextlib import contextmanager
import fcntl
import os
from pathlib import Path
import tempfile

from wearreel.catalogue.service import identifier,object_of

from .contracts import AlreadySealed,Change,Missing
from .snapshot import decode,encode,fingerprint,opening


def record_for(snapshot, family, key):
    try:
        return snapshot['records'][family][key]
    except KeyError as error:
        raise Missing(f'{family}/{key} is absent') from error


class Vault:
    def __init__(self,folder):
        self.folder=Path(folder)
        self.folder.mkdir(parents=True,exist_ok=True)

    def _paths(self,name):
        safe=identifier(name,'shelf')
        return self.folder/(safe+'.rack'),self.folder/(safe+'.lock')

    @contextmanager
    def _locked(self,name):
        data,lock=self._paths(name)
        with lock.open('a+b') as sidecar:
            fcntl.flock(sidecar,fcntl.LOCK_EX)
            try:
                yield data
            finally:
                fcntl.flock(sidecar,fcntl.LOCK_UN)

    def _write(self,path,new):
        fd,tmp=tempfile.mkstemp(prefix='.staging-',dir=self.folder)
        try:
            with os.fdopen(fd,'wb') as output:
                output.write(encode(new))
                output.flush()
                os.fsync(output.fileno())
            os.replace(tmp,path)
            directory=os.open(self.folder,os.O_DIRECTORY)
            try:
                os.fsync(directory)
            finally:
                os.close(directory)
        finally:
            Path(tmp).unlink(missing_ok=True)

    def _load(self,path,name):
        try:
            return decode(path.read_bytes(),name)
        except FileNotFoundError as error:
            raise Missing(f'shelf {name} is absent') from error

    def snapshot(self,name):
        data,_=self._paths(name)
        return self._load(data,name)

    def create(self,shelf):
        name=shelf['id']
        with self._locked(name) as file:
            if file.exists():
                raise AlreadySealed(f'shelf {name} is sealed')
            self._write(file,opening(shelf))
        return {'shelf':name,'revision':0}

    def transact(self,name,arrange):
        with self._locked(name) as file:
            body=self._load(file,name)
            operation=arrange(body)
            if not isinstance(operation,Change):
                raise TypeError('transaction must produce one shelf change')
            records=body['records'][operation.kind]
            if operation.key in records:
                raise AlreadySealed(f'{operation.kind}/{operation.key} is sealed')
            records[operation.key]=operation.body
            body['revision']+=1
            self._write(file,body)
            return operation.body

    def list_shelves(self):
        return sorted(path.stem for path in self.folder.glob('*.rack') if path.is_file())


def revision_index(snapshot):
    """Return a stable fingerprint plus the identifiers included in its generation."""
    records = snapshot['records']
    return {
        'shelf': snapshot['shelf']['id'],
        'revision': snapshot['revision'],
        'fingerprint': fingerprint(snapshot),
        'collections': [
            {'collection': name, 'sealed': len(values), 'first': min(values, default=None),
             'last': max(values, default=None)}
            for name, values in sorted(records.items())
        ],
    }


def changed_records(snapshot, previous):
    if previous['shelf'] != snapshot['shelf']:
        raise ValueError('shelf snapshots are unrelated')
    if previous['revision'] > snapshot['revision']:
        raise ValueError('requested generation is newer than current shelf')
    current = snapshot['records']
    added = {}
    for family, before in previous['records'].items():
        after = current[family]
        if any(after.get(key) != value for key, value in before.items()):
            raise ValueError('prior generation contains rewritten material')
        extra = sorted(after.keys() - before.keys())
        if extra:
            added[family] = extra
    return {'shelf': snapshot['shelf']['id'], 'from': previous['revision'],
            'to': snapshot['revision'], 'sealed_after': added}


def revision_delta(snapshot, request):
    object_of(request, ('snapshot',))
    prior_envelope = request['snapshot']
    if not isinstance(prior_envelope, str):
        raise ValueError('prior snapshot must be supplied as an envelope string')
    previous = decode(prior_envelope.encode(), snapshot['shelf']['id'])
    return changed_records(snapshot, previous)
