import json
from pathlib import Path

from wearreel.catalogue.service import read_pass, read_shelf
from wearreel.mount.service import mount_record
from wearreel.reel.service import print_reel

EXAMPLES = Path(__file__).resolve().parents[1] / 'examples'
PIECES = ['edge-a', 'edge-b', 'edge-c', 'edge-d', 'edge-e', 'edge-f']


def data(name):
    return json.loads((EXAMPLES / f'{name}.json').read_text())


def shelf():
    return read_shelf(data('shelf'))


def pass_recorded(name):
    return read_pass(data(name), shelf())


def witness():
    return {
        'id':'card', 'first':'prior', 'second':'stable', 'inspector':'observer', 'agreement':[1,1],
        'families':[{'id':f'g{i+1}','members':[PIECES[i],PIECES[i+3]]} for i in range(3)],
    }


def reel(pieces=None):
    order = data('manual')
    if pieces is not None:
        order['pieces'] = pieces
    return print_reel(shelf(), order)


def inserted(record, **extras):
    mount = {'id':'session','station':'scope','orientation':1,'trim_front':0,'trim_back':0,
             'reel_digest':record['digest'], **extras}
    return mount_record(mount, record)


def claim(purpose='piece', select=None, name='sample'):
    return {'id':name,'purpose':purpose,'recipient':'reviewer','select':select or ['edge-b']}
