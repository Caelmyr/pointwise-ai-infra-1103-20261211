"""Adopt material order and find windows for uninterrupted reading."""
import hashlib
import json

from wearreel.catalogue.service import count

from .build import assemble,read_order,read_stock


def print_reel(shelf, raw, dossier=None):
    order=read_order(raw)
    if order.dossier is not None:
        if dossier is None or dossier['id']!=order.dossier:
            raise ValueError('missing or superseded dossier')
        if dossier['inspector']==order.operator:
            raise ValueError('independent inspector required')
        source={item for family in dossier['families'] for item in family['members']}
        if set(order.pieces)!=source:
            raise ValueError('dossier-backed reel must cover the common observed pieces')
    spans,payload=assemble(shelf,order)
    imprint={'shelf':shelf.name,'reel':order.name,'operator':order.operator,
             'dossier':order.dossier,'stock':order.stock.record(),'spans':spans,'cells':payload}
    digest=hashlib.sha256(json.dumps(imprint,sort_keys=True,separators=(',',':')).encode()).hexdigest()
    return {**imprint,'digest':digest}


def strip_sample(record, start, end):
    lo=count(start,'start',0,len(record['cells']))
    hi=count(end,'end',lo,len(record['cells']))
    return {'reel':record['reel'],'span':[lo,hi],'values':record['cells'][lo:hi],
            'pieces':[span['piece'] for span in record['spans'] if lo<hi and span['start']<hi and lo<span['end']]}


def find_contiguous(record, selected):
    wanted=set(selected)
    indices=[i for i,row in enumerate(record['spans']) if row['piece'] in wanted]
    if len(indices)!=len(wanted) or not indices:
        raise ValueError('request refers to pieces absent from the finished reel')
    lo,hi=indices[0],indices[-1]+1
    if hi-lo!=len(indices):
        raise ValueError('requested pieces do not fit one contiguous read window')
    chosen=record['spans'][lo:hi]
    return [chosen[0]['start'],chosen[-1]['end']],[span['piece'] for span in chosen]


def stock_report(record):
    stock=record['stock']
    work=sum(span['end']-span['start'] for span in record['spans'])
    left=stock['leader']
    right=stock['trailer']
    return {'reel':record['reel'],'size':len(record['cells']),'capacity':stock['capacity'],
            'printed_cells':work,'first_image_cell':left,'last_image_end':left+work,
            'unused_stock':stock['capacity']-left-work-right,'piece_count':len(record['spans'])}


def edge_inventory(shelf, record):
    """Report which original joints remain directional neighbors on a reel."""
    indices = {span['piece']: (i, span) for i, span in enumerate(record['spans'])}
    rows = []
    for first, second in zip(shelf.pieces, shelf.pieces[1:]):
        left = indices.get(first.name)
        right = indices.get(second.name)
        row = {'upstream': first.name, 'downstream': second.name}
        if left is None or right is None:
            row['condition'] = 'absent'
        elif right[0] == left[0] + 1:
            row['condition'] = 'continuous'
            row['junction'] = right[1]['start']
        elif left[0] == right[0] + 1:
            row['condition'] = 'reverse-order'
            row['junction'] = left[1]['start']
        else:
            row['condition'] = 'interleaved'
            row['intervening_pieces'] = abs(right[0] - left[0]) - 1
        rows.append(row)
    return {'reel': record['reel'], 'joints': rows}


def print_usage(shelf, record):
    stages = {}
    for span in record['spans']:
        piece = shelf.piece(span['piece'])
        stage = stages.setdefault(piece.stage, {'pieces': 0, 'cells': 0})
        stage['pieces'] += 1
        stage['cells'] += span['end'] - span['start']
    return {'reel': record['reel'], 'stock': stock_report(record), 'printed_by_stage': stages}


def splice_inspection(record, radius):
    radius = count(radius, 'inspection radius', 1, 16)
    cells = record['cells']
    samples = []
    for before, after in zip(record['spans'], record['spans'][1:]):
        point = after['start']
        lo = max(before['start'], point - radius)
        hi = min(after['end'], point + radius)
        samples.append({
            'preceding': before['piece'],
            'following': after['piece'],
            'joint': point,
            'left_span': [lo, point],
            'left_values': cells[lo:point],
            'right_span': [point, hi],
            'right_values': cells[point:hi],
        })
    return {'reel': record['reel'], 'radius': radius, 'samples': samples}
