"""Preserve source samples, their acquisition order and side-specific labels."""
from .contracts import MAX_PIECES, Pass, Shelf
from .parse import collection, count, identifier, object_of, piece_from


def read_shelf(raw):
    object_of(raw, ('id', 'tool', 'pieces'))
    pieces = sorted((piece_from(item) for item in collection(raw['pieces'], 'pieces', 1, MAX_PIECES)),
                    key=lambda item: item.order)
    if len({piece.name for piece in pieces}) != len(pieces):
        raise ValueError('duplicate source piece')
    if len({piece.order for piece in pieces}) != len(pieces):
        raise ValueError('duplicate acquisition position')
    return Shelf(identifier(raw['id'], 'shelf'), identifier(raw['tool'], 'tool'), tuple(pieces))


def shelf_record(shelf):
    return {'id': shelf.name,'tool': shelf.tool,'pieces': [
        {'id': p.name,'stage': p.stage,'order': p.order,'cells': list(p.cells)} for p in shelf.pieces]}


def read_pass(raw, shelf):
    object_of(raw, ('id','model','assignments'))
    source = {piece.name for piece in shelf.pieces}
    seen = {}
    for row in collection(raw['assignments'],'assignments',0,MAX_PIECES):
        object_of(row,('piece','group'))
        name = identifier(row['piece'],'piece')
        if name not in source or name in seen:
            raise ValueError('assignments require unique known pieces')
        seen[name] = identifier(row['group'],'group')
    return Pass(identifier(raw['id'],'pass'),identifier(raw['model'],'model'),tuple(sorted(seen.items())))


def pass_record(item):
    return {'id':item.name,'model':item.model,
            'assignments':[{'piece':name,'group':group} for name,group in item.assignments]}


def material(shelf):
    stages = {}
    for piece in shelf.pieces:
        record = stages.setdefault(piece.stage, {'pieces': 0,'cells': 0,'darkest':255,'lightest':0})
        record['pieces'] += 1
        record['cells'] += len(piece.cells)
        record['darkest'] = min(record['darkest'], min(piece.cells))
        record['lightest'] = max(record['lightest'], max(piece.cells))
    return {'id':shelf.name,'tool':shelf.tool,'stage_support':stages}


def source_window(shelf, raw):
    object_of(raw,('start','end'),('stage',))
    start = count(raw['start'],'start acquisition',0,1_000_000)
    end = count(raw['end'],'end acquisition',start,1_000_000)
    stage = raw.get('stage')
    if stage is not None:
        stage = identifier(stage,'stage')
    items = [p for p in shelf.pieces if start<=p.order<end and (stage is None or p.stage==stage)]
    return {'shelf':shelf.name,'window':[start,end],'stage':stage,'pieces':[
        {'id':p.name,'order':p.order,'stage':p.stage,'cell_count':len(p.cells),
         'extent':[min(p.cells),max(p.cells)]} for p in items]}


def source_profile(shelf, name):
    piece = shelf.piece(name)
    histogram = [0] * 16
    for cell in piece.cells:
        histogram[cell // 16] += 1
    return {
        'shelf': shelf.name,
        'piece': piece.name,
        'stage': piece.stage,
        'order': piece.order,
        'values': list(piece.cells),
        'gray_buckets': histogram,
        'sum': sum(piece.cells),
    }


def acquisition_gaps(shelf):
    holes = []
    for first, second in zip(shelf.pieces, shelf.pieces[1:]):
        missing = second.order - first.order - 1
        if missing:
            holes.append({
                'after': first.name,
                'before': second.name,
                'span': [first.order + 1, second.order],
                'slots': missing,
            })
    return {'shelf': shelf.name, 'acquisitions': len(shelf.pieces), 'gaps': holes}


def acquisition_contact(shelf, request):
    object_of(request, ('pieces',))
    requested = [identifier(value, 'piece') for value in collection(request['pieces'], 'pieces', 1, MAX_PIECES)]
    if len(set(requested)) != len(requested):
        raise ValueError('contact sheet requires distinct pieces')
    known = {piece.name: piece for piece in shelf.pieces}
    rows = []
    for name in requested:
        piece = known.get(name)
        if piece is None:
            raise ValueError(f'{name} is not in the source shelf')
        rows.append({
            'piece': name,
            'order': piece.order,
            'first_gray': piece.cells[0],
            'last_gray': piece.cells[-1],
            'cell_count': len(piece.cells),
            'stage': piece.stage,
        })
    return {'shelf': shelf.name, 'contact': rows}
