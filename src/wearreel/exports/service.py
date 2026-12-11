"""Deliver station-level material and receipt inventories."""
from wearreel.catalogue.service import count,identifier,object_of

from .ledgers import as_csv,recipient_status,rows


def inventory(snapshot):
    records=snapshot['records']
    return {'shelf':snapshot['shelf']['id'],'revision':snapshot['revision'],
            'contents':{name:sorted(group) for name,group in records.items()}}


def _rows(snapshot):
    records=snapshot['records']
    return rows(records['receipts'],records['acknowledgements'])


def delivery_export(snapshot):
    return as_csv(_rows(snapshot))


def desks(snapshot):
    return {'shelf':snapshot['shelf']['id'],'revision':snapshot['revision'],
            'desks':recipient_status(_rows(snapshot))}


def recipient_page(snapshot, raw):
    object_of(raw,('recipient',),('limit','after'))
    name=identifier(raw['recipient'],'recipient')
    limit=count(raw.get('limit',25),'limit',1,100)
    after=raw.get('after')
    if after is not None:
        after=identifier(after,'after')
    selection=[row for row in _rows(snapshot) if row.recipient==name and (after is None or row.identifier>after)]
    return {'recipient':name,'rows':[row.record() for row in selection[:limit]],
            'after':selection[limit-1].identifier if len(selection)>limit else None}


def load_report(snapshot):
    records=snapshot['records']
    sources={}
    for dossier in records['dossiers'].values():
        for key in (dossier['first'],dossier['second']):
            sources.setdefault(key,set()).add(dossier['id'])
    rows=[]
    for name,reel in sorted(records['reels'].items()):
        mounts=[i['id'] for i in records['mounts'].values() if i['reel']==name]
        accepted=[r['id'] for r in records['receipts'].values()
                  if r['reel']==name and r['id'] in records['acknowledgements']]
        rows.append({'reel':name,'dossier':reel['dossier'],'mounts':sorted(mounts),
                     'acknowledged_reads':sorted(accepted),'cells':len(reel['cells'])})
    return {'revision':snapshot['revision'],'pass_dossiers':{k:sorted(v) for k,v in sorted(sources.items())},
            'reels':rows}


def mount_ledger(snapshot, mount):
    records = snapshot['records']
    mounted = records['mounts'][mount]
    by_purpose = {}
    for entry in _rows(snapshot):
        if entry.mount != mount:
            continue
        group = by_purpose.setdefault(entry.purpose, {'receipts': [], 'accepted': [], 'cells': 0})
        group['receipts'].append(entry.identifier)
        group['cells'] += entry.cells
        if entry.acknowledged:
            group['accepted'].append(entry.identifier)
    return {
        'mount': mount,
        'station': mounted['station'],
        'reel': mounted['reel'],
        'revision': snapshot['revision'],
        'purposes': by_purpose,
    }


def pending_dispatches(snapshot, request):
    object_of(request, (), ('station', 'purpose', 'limit'))
    limit = count(request.get('limit', 30), 'limit', 1, 100)
    station = request.get('station')
    purpose = request.get('purpose')
    if station is not None:
        station = identifier(station, 'station')
    if purpose is not None and purpose not in {'piece', 'family', 'seam'}:
        raise ValueError('unknown dispatch purpose')
    mounts = snapshot['records']['mounts']
    matches = []
    for row in _rows(snapshot):
        mounted = mounts[row.mount]
        if row.acknowledged:
            continue
        if station is not None and mounted['station'] != station:
            continue
        if purpose is not None and row.purpose != purpose:
            continue
        matches.append({**row.record(), 'station': mounted['station']})
    return {'revision': snapshot['revision'], 'matching': len(matches), 'dispatches': matches[:limit]}


def reel_dispatches(snapshot, reel):
    selections = [row for row in _rows(snapshot) if row.reel == reel]
    locations = recipient_status(selections)
    return {
        'reel': reel, 'revision': snapshot['revision'],
        'delivery_count': len(selections), 'desks': locations,
    }


def acknowledgement_summary(snapshot, request):
    object_of(request, (), ('desk', 'recipient'))
    records = snapshot['records']
    desk = request.get('desk')
    recipient = request.get('recipient')
    if desk is not None:
        desk = identifier(desk, 'desk')
    if recipient is not None:
        recipient = identifier(recipient, 'recipient')
    groups = {}
    for name, ack in sorted(records['acknowledgements'].items()):
        if (desk is not None and ack['desk'] != desk) or (recipient is not None and ack['recipient'] != recipient):
            continue
        receipt = records['receipts'][name]
        key = (ack['desk'], receipt['purpose'])
        group = groups.setdefault(key, {'desk': key[0], 'purpose': key[1], 'count': 0, 'cells': 0})
        group['count'] += 1
        group['cells'] += ack['samples']
    return {'revision': snapshot['revision'], 'totals': [groups[key] for key in sorted(groups)]}
