"""Encode shelf-local snapshots with a verified material fingerprint."""
import hashlib
import json

from .contracts import BadSnapshot,FAMILIES


def _text(value):
    return json.dumps(value,sort_keys=True,ensure_ascii=False,separators=(',',':'),allow_nan=False)


def fingerprint(body):
    return hashlib.sha256(_text(body).encode()).hexdigest()


def encode(body):
    checksum=fingerprint(body)
    return (_text({'body':body,'sha256':checksum})+'\n').encode()


def decode(data, expected):
    try:
        wrapped=json.loads(data)
        body=wrapped['body']
        digest=fingerprint(body)
        if wrapped['sha256']!=digest or body['shelf']['id']!=expected:
            raise ValueError('shelf envelope fingerprint differs')
        records=body['records']
        if set(records)!=set(FAMILIES) or any(not isinstance(v,dict) for v in records.values()):
            raise ValueError('unknown collection in shelf snapshot')
        if body['revision']!=sum(len(group) for group in records.values()):
            raise ValueError('generation does not match sealed material')
        return body
    except (KeyError,ValueError,TypeError,UnicodeError) as error:
        raise BadSnapshot(str(error)) from error


def opening(record):
    return {'shelf':record,'records':{key:{} for key in FAMILIES},'revision':0}
